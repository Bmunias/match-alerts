"""Persistence for match snapshots and alerts (PostgreSQL in production, SQLite locally)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import (
    JSON,
    DateTime,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
    func,
    select,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool

from match_alerts.models import Alert, MatchSnapshot, MatchStatus, TeamStats


class Base(DeclarativeBase):
    pass


class SnapshotRow(Base):
    __tablename__ = "match_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_id: Mapped[str] = mapped_column(String(32), index=True)
    league: Mapped[str] = mapped_column(String(120))
    minute: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16))
    home_stats: Mapped[dict] = mapped_column(JSON)
    away_stats: Mapped[dict] = mapped_column(JSON)
    captured_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class AlertRow(Base):
    __tablename__ = "alerts"
    __table_args__ = (UniqueConstraint("rule_name", "match_id", "team", name="uq_alert_once"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_name: Mapped[str] = mapped_column(String(120))
    match_id: Mapped[str] = mapped_column(String(32), index=True)
    team: Mapped[str] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(String(500))
    minute: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)


# Timestamps are stored as naive UTC so SQLite and PostgreSQL behave the same.
def _to_db_time(value: datetime) -> datetime:
    return value.astimezone(UTC).replace(tzinfo=None)


def _from_db_time(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC)


def _row_to_snapshot(row: SnapshotRow) -> MatchSnapshot:
    return MatchSnapshot(
        match_id=row.match_id,
        league=row.league,
        minute=row.minute,
        status=MatchStatus(row.status),
        home=TeamStats(**row.home_stats),
        away=TeamStats(**row.away_stats),
        captured_at=_from_db_time(row.captured_at),
    )


def _row_to_alert(row: AlertRow) -> Alert:
    return Alert(
        rule_name=row.rule_name,
        match_id=row.match_id,
        team=row.team,
        message=row.message,
        minute=row.minute,
        created_at=_from_db_time(row.created_at),
    )


class Repository:
    def __init__(self, database_url: str) -> None:
        kwargs: dict = {}
        if database_url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
            if database_url in ("sqlite://", "sqlite:///:memory:"):
                kwargs["poolclass"] = StaticPool  # share one in-memory database
        self._engine = create_engine(database_url, **kwargs)
        self._session = sessionmaker(self._engine, expire_on_commit=False)
        Base.metadata.create_all(self._engine)

    # ---------- writes ----------

    def save_snapshots(self, snapshots: list[MatchSnapshot]) -> None:
        if not snapshots:
            return
        with self._session.begin() as session:
            session.add_all(
                SnapshotRow(
                    match_id=s.match_id,
                    league=s.league,
                    minute=s.minute,
                    status=s.status.value,
                    home_stats=s.home.model_dump(),
                    away_stats=s.away.model_dump(),
                    captured_at=_to_db_time(s.captured_at),
                )
                for s in snapshots
            )

    def save_alert(self, alert: Alert) -> bool:
        """Store an alert. Returns False if the same alert was already stored."""
        try:
            with self._session.begin() as session:
                session.add(
                    AlertRow(
                        rule_name=alert.rule_name,
                        match_id=alert.match_id,
                        team=alert.team,
                        message=alert.message,
                        minute=alert.minute,
                        created_at=_to_db_time(alert.created_at),
                    )
                )
            return True
        except IntegrityError:
            return False

    # ---------- reads ----------

    def sent_alert_keys(self) -> list[tuple[str, str, str]]:
        with self._session() as session:
            rows = session.execute(select(AlertRow.rule_name, AlertRow.match_id, AlertRow.team))
            return [(r.rule_name, r.match_id, r.team) for r in rows]

    def recent_alerts(self, limit: int = 50) -> list[Alert]:
        with self._session() as session:
            rows = session.scalars(
                select(AlertRow).order_by(AlertRow.created_at.desc(), AlertRow.id.desc()).limit(limit)
            )
            return [_row_to_alert(r) for r in rows]

    def live_matches(self, max_age: timedelta = timedelta(minutes=15)) -> list[MatchSnapshot]:
        """Latest snapshot of every match that was live within `max_age`."""
        since = _to_db_time(datetime.now(UTC) - max_age)
        latest_ids = (
            select(func.max(SnapshotRow.id))
            .where(SnapshotRow.captured_at >= since)
            .group_by(SnapshotRow.match_id)
        )
        with self._session() as session:
            rows = session.scalars(
                select(SnapshotRow)
                .where(SnapshotRow.id.in_(latest_ids), SnapshotRow.status == MatchStatus.LIVE.value)
                .order_by(SnapshotRow.league, SnapshotRow.match_id)
            )
            return [_row_to_snapshot(r) for r in rows]

    def match_history(self, match_id: str) -> list[MatchSnapshot]:
        with self._session() as session:
            rows = session.scalars(
                select(SnapshotRow).where(SnapshotRow.match_id == match_id).order_by(SnapshotRow.id)
            )
            return [_row_to_snapshot(r) for r in rows]

    def close(self) -> None:
        self._engine.dispose()
