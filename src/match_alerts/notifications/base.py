from __future__ import annotations

from abc import ABC, abstractmethod

from match_alerts.models import Alert


class Notifier(ABC):
    @abstractmethod
    def send(self, alert: Alert) -> None:
        """Deliver one alert. Implementations should raise on failure."""


class ConsoleNotifier(Notifier):
    """Prints alerts. Used when no Discord webhook is configured."""

    def send(self, alert: Alert) -> None:
        print(f"[ALERT] {alert.minute}' {alert.rule_name}: {alert.message}")
