"""Sends alerts to a Discord channel through an incoming webhook."""
from __future__ import annotations

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from match_alerts.models import Alert
from match_alerts.notifications.base import Notifier


class DiscordNotifier(Notifier):
    def __init__(self, webhook_url: str, timeout: float = 10.0) -> None:
        self._webhook_url = webhook_url
        self._client = httpx.Client(timeout=timeout)

    @staticmethod
    def build_payload(alert: Alert) -> dict[str, object]:
        return {
            "embeds": [
                {
                    "title": alert.rule_name,
                    "description": alert.message,
                    "fields": [
                        {"name": "Team", "value": alert.team, "inline": True},
                        {"name": "Minute", "value": str(alert.minute), "inline": True},
                    ],
                }
            ]
        }

    @retry(
        retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    def send(self, alert: Alert) -> None:
        response = self._client.post(self._webhook_url, json=self.build_payload(alert))
        response.raise_for_status()
