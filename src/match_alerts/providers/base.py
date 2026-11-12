"""Interface implemented by every data source.

The pipeline depends only on StatsProvider, so data sources can be swapped without
changing the analysis or notification code.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from match_alerts.models import MatchSnapshot


class StatsProvider(ABC):
    @abstractmethod
    def fetch_live_matches(self) -> list[MatchSnapshot]:
        """Return a snapshot of every match currently in play."""

    def close(self) -> None:  # noqa: B027
        """Release resources such as HTTP connections."""
