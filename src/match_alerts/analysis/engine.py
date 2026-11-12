"""Evaluates every rule against every live match and drops alerts already sent."""
from __future__ import annotations

from collections.abc import Iterable

from match_alerts.analysis.rules import ThresholdRule
from match_alerts.models import Alert, MatchSnapshot, MatchStatus


class AlertEngine:
    def __init__(
        self,
        rules: list[ThresholdRule],
        already_sent: Iterable[tuple[str, str, str]] = (),
    ) -> None:
        self._rules = rules
        # Seeded from the database on startup so a restart doesn't resend old alerts.
        self._sent: set[tuple[str, str, str]] = set(already_sent)

    def process(self, snapshots: Iterable[MatchSnapshot]) -> list[Alert]:
        new_alerts: list[Alert] = []
        for snapshot in snapshots:
            if snapshot.status is not MatchStatus.LIVE:
                continue
            for rule in self._rules:
                for alert in rule.evaluate(snapshot):
                    if alert.dedupe_key not in self._sent:
                        self._sent.add(alert.dedupe_key)
                        new_alerts.append(alert)
        return new_alerts
