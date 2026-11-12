import pytest

from match_alerts.models import MatchSnapshot, MatchStatus, TeamStats


def make_snapshot(
    match_id: str = "m1",
    minute: int = 30,
    status: MatchStatus = MatchStatus.LIVE,
    home: dict | None = None,
    away: dict | None = None,
) -> MatchSnapshot:
    return MatchSnapshot(
        match_id=match_id,
        league="Test League",
        minute=minute,
        status=status,
        home=TeamStats(name="Home FC", **(home or {})),
        away=TeamStats(name="Away FC", **(away or {})),
    )


@pytest.fixture
def snapshot_factory():
    return make_snapshot
