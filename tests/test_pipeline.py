from match_alerts.analysis import AlertEngine, ThresholdRule
from match_alerts.models import Alert, MatchSnapshot
from match_alerts.notifications import Notifier
from match_alerts.pipeline import Pipeline
from match_alerts.providers import MockProvider, StatsProvider

RULE = ThresholdRule(name="Any corner", stat="corners", operator=">=", value=0)


class RecordingNotifier(Notifier):
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[Alert] = []
        self.fail = fail

    def send(self, alert: Alert) -> None:
        if self.fail:
            raise RuntimeError("webhook down")
        self.sent.append(alert)


class MemoryStore:
    def __init__(self) -> None:
        self.snapshots: list[MatchSnapshot] = []
        self.alerts: list[Alert] = []

    def save_snapshots(self, snapshots: list[MatchSnapshot]) -> None:
        self.snapshots.extend(snapshots)

    def save_alert(self, alert: Alert) -> bool:
        self.alerts.append(alert)
        return True


class BrokenProvider(StatsProvider):
    def fetch_live_matches(self) -> list[MatchSnapshot]:
        raise ConnectionError("API unreachable")


def make_pipeline(provider, notifier, store=None, already_sent=()):
    engine = AlertEngine([RULE], already_sent=already_sent)
    return Pipeline(provider, engine, notifier, poll_interval=0, store=store, sleep=lambda _: None)


def test_run_once_sends_alerts_from_mock_data():
    notifier = RecordingNotifier()
    sent = make_pipeline(MockProvider(seed=1), notifier).run_once()
    assert sent == len(notifier.sent) == 4  # 2 matches x 2 teams


def test_snapshots_and_alerts_are_stored():
    store = MemoryStore()
    make_pipeline(MockProvider(seed=1), RecordingNotifier(), store).run_once()
    assert len(store.snapshots) == 2
    assert len(store.alerts) == 4


def test_failed_notifications_are_not_stored_as_sent():
    store = MemoryStore()
    make_pipeline(MockProvider(seed=1), RecordingNotifier(fail=True), store).run_once()
    assert store.alerts == []


def test_alerts_sent_before_a_restart_are_not_repeated():
    first = RecordingNotifier()
    make_pipeline(MockProvider(seed=1), first).run_once()
    keys = [a.dedupe_key for a in first.sent]

    second = RecordingNotifier()
    make_pipeline(MockProvider(seed=1), second, already_sent=keys).run_once()
    assert second.sent == []


def test_provider_failure_does_not_crash():
    assert make_pipeline(BrokenProvider(), RecordingNotifier()).run_once() == 0


def test_run_forever_stops_after_max_cycles():
    notifier = RecordingNotifier()
    make_pipeline(MockProvider(seed=1), notifier).run_forever(max_cycles=3)
    assert len(notifier.sent) == 4  # no repeats across cycles
