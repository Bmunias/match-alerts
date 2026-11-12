"""Converts API-Football v3 JSON into MatchSnapshot objects.

Kept separate from the HTTP client so the mapping can be tested against saved
responses without any network calls.
"""
from __future__ import annotations

from typing import Any

from match_alerts.models import MatchSnapshot, MatchStatus, TeamStats

LIVE_STATUSES = {"1H", "HT", "2H", "ET", "BT", "P", "LIVE", "INT", "SUSP"}
FINISHED_STATUSES = {"FT", "AET", "PEN", "AWD", "WO", "ABD", "CANC"}

# API-Football statistic name -> TeamStats field
STAT_FIELDS = {
    "Shots on Goal": "shots_on_target",
    "Total Shots": "shots",
    "Ball Possession": "possession_pct",
    "Corner Kicks": "corners",
    "Fouls": "fouls",
    "Yellow Cards": "yellow_cards",
    "Red Cards": "red_cards",
}


def parse_status(short: str | None) -> MatchStatus:
    if short in LIVE_STATUSES:
        return MatchStatus.LIVE
    if short in FINISHED_STATUSES:
        return MatchStatus.FINISHED
    return MatchStatus.SCHEDULED


def _stat_value(raw: Any) -> float:
    """Values come back as ints, percentage strings like "55%", or null."""
    if raw is None:
        return 0
    if isinstance(raw, str):
        raw = raw.strip().rstrip("%") or "0"
    return float(raw)


def parse_team_stats(name: str, goals: int | None, statistics: list[dict[str, Any]]) -> TeamStats:
    values: dict[str, Any] = {"name": name, "goals": goals or 0}
    for entry in statistics:
        field = STAT_FIELDS.get(entry.get("type", ""))
        if field is None:
            continue
        number = _stat_value(entry.get("value"))
        values[field] = number if field == "possession_pct" else int(number)
    return TeamStats(**values)


def parse_fixture(fixture: dict[str, Any], statistics: list[dict[str, Any]]) -> MatchSnapshot:
    """Build a snapshot from one item of /fixtures plus its /fixtures/statistics response."""
    teams = fixture["teams"]
    goals = fixture.get("goals") or {}
    status = fixture["fixture"]["status"]

    stats_by_team_id = {entry["team"]["id"]: entry.get("statistics", []) for entry in statistics}
    home_id, away_id = teams["home"]["id"], teams["away"]["id"]

    return MatchSnapshot(
        match_id=str(fixture["fixture"]["id"]),
        league=fixture["league"]["name"],
        minute=status.get("elapsed") or 0,
        status=parse_status(status.get("short")),
        home=parse_team_stats(teams["home"]["name"], goals.get("home"), stats_by_team_id.get(home_id, [])),
        away=parse_team_stats(teams["away"]["name"], goals.get("away"), stats_by_team_id.get(away_id, [])),
    )
