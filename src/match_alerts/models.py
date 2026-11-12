"""Domain models shared by every layer of the pipeline."""
from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


class MatchStatus(str, Enum):
    SCHEDULED = "scheduled"
    LIVE = "live"
    FINISHED = "finished"


class TeamStats(BaseModel):
    name: str
    goals: int = 0
    shots: int = 0
    shots_on_target: int = 0
    possession_pct: float = Field(default=50.0, ge=0, le=100)
    corners: int = 0
    fouls: int = 0
    yellow_cards: int = 0
    red_cards: int = 0


class MatchSnapshot(BaseModel):
    """Live statistics for one match at one point in time."""

    match_id: str
    league: str
    minute: int = Field(ge=0)
    status: MatchStatus
    home: TeamStats
    away: TeamStats
    captured_at: datetime = Field(default_factory=utc_now)


class Alert(BaseModel):
    rule_name: str
    match_id: str
    team: str
    message: str
    minute: int
    created_at: datetime = Field(default_factory=utc_now)

    @property
    def dedupe_key(self) -> tuple[str, str, str]:
        """An alert fires at most once per rule, per match, per team."""
        return (self.rule_name, self.match_id, self.team)
