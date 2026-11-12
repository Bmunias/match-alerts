"""The polling loop: fetch -> store -> analyze -> notify, then sleep."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Protocol

from match_alerts.analysis import AlertEngine
from match_alerts.models import Alert, MatchSnapshot
from match_alerts.notifications import Notifier
from match_alerts.providers import StatsProvider

logger = logging.getLogger(__name__)


class SnapshotStore(Protocol):
    def save_snapshots(self, snapshots: list[MatchSnapshot]) -> None: ...
    def save_alert(self, alert: Alert) -> bool: ...


class Pipeline:
    def __init__(
        self,
        provider: StatsProvider,
        engine: AlertEngine,
        notifier: Notifier,
        poll_interval: float,
        store: SnapshotStore | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._provider = provider
        self._engine = engine
        self._notifier = notifier
        self._poll_interval = poll_interval
        self._store = store
        self._sleep = sleep

    def run_once(self) -> int:
        """Run one poll cycle and return the number of alerts delivered."""
        try:
            snapshots = self._provider.fetch_live_matches()
        except Exception:
            logger.exception("Fetching live matches failed; retrying next cycle")
            return 0

        if self._store is not None:
            try:
                self._store.save_snapshots(snapshots)
            except Exception:
                logger.exception("Saving snapshots failed")

        sent = 0
        for alert in self._engine.process(snapshots):
            try:
                self._notifier.send(alert)
                sent += 1
            except Exception:
                logger.exception("Failed to send alert %s", alert.dedupe_key)
                continue
            if self._store is not None:
                try:
                    self._store.save_alert(alert)
                except Exception:
                    logger.exception("Saving alert %s failed", alert.dedupe_key)

        logger.info("Polled %d live matches, sent %d alerts", len(snapshots), sent)
        return sent

    def run_forever(self, max_cycles: int | None = None) -> None:
        cycles = 0
        try:
            while max_cycles is None or cycles < max_cycles:
                self.run_once()
                cycles += 1
                if max_cycles is None or cycles < max_cycles:
                    self._sleep(self._poll_interval)
        except KeyboardInterrupt:
            logger.info("Stopped")
        finally:
            self._provider.close()
