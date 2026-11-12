"""Simulated live matches for local development and demos (no API key or quota needed)."""
from __future__ import annotations

import random

from match_alerts.models import MatchSnapshot, MatchStatus, TeamStats
from match_alerts.providers.base import StatsProvider


class MockProvider(StatsProvider):
    """Simulates two matches whose stats grow a little on every poll."""

    def __init__(self, seed: int | None = None) -> None:
        self._rng = random.Random(seed)
        self._minute = 0
        self._matches = {
            "mock-1": (TeamStats(name="CF Montréal"), TeamStats(name="Toronto FC")),
            "mock-2": (TeamStats(name="Arsenal"), TeamStats(name="Chelsea")),
        }

    def fetch_live_matches(self) -> list[MatchSnapshot]:
        self._minute = min(self._minute + 5, 90)
        snapshots = []
        for match_id, (home, away) in self._matches.items():
            for team in (home, away):
                team.shots += self._rng.randint(0, 2)
                team.shots_on_target = min(team.shots, team.shots_on_target + self._rng.randint(0, 1))
                team.corners += self._rng.randint(0, 1)
            home.possession_pct = round(self._rng.uniform(35, 75), 1)
            away.possession_pct = round(100 - home.possession_pct, 1)
            snapshots.append(
                MatchSnapshot(
                    match_id=match_id,
                    league="Mock League",
                    minute=self._minute,
                    status=MatchStatus.LIVE if self._minute < 90 else MatchStatus.FINISHED,
                    home=home.model_copy(),
                    away=away.model_copy(),
                )
            )
        return snapshots
