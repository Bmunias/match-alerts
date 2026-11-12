from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("sqlalchemy")

from match_alerts.models import Alert, MatchStatus  # noqa: E402
from match_alerts.storage import Repository  # noqa: E402


@pytest.fixture
def repo():
    repository = Repository("sqlite://")
    yield repository
    repository.close()


def make_alert(**overrides):
    base = {"rule_name": "Shots", "match_id": "m1", "team": "Home FC", "message": "6 shots", "minute": 40}
    return Alert(**{**base, **overrides})


def test_snapshots_round_trip(repo, snapshot_factory):
    repo.save_snapshots([snapshot_factory(match_id="m1", home={"shots": 9, "possession_pct": 61.5})])
    history = repo.match_history("m1")
    assert len(history) == 1
    assert history[0].home.shots == 9
    assert history[0].home.possession_pct == 61.5
    assert history[0].captured_at.tzinfo is not None


def test_live_matches_returns_latest_snapshot_per_match(repo, snapshot_factory):
    repo.save_snapshots([snapshot_factory(match_id="m1", minute=10)])
    repo.save_snapshots([snapshot_factory(match_id="m1", minute=25)])
    repo.save_snapshots([snapshot_factory(match_id="m2", minute=70)])
    live = {s.match_id: s.minute for s in repo.live_matches()}
    assert live == {"m1": 25, "m2": 70}


def test_live_matches_excludes_finished_and_stale(repo, snapshot_factory):
    stale = snapshot_factory(match_id="old")
    stale.captured_at = datetime.now(UTC) - timedelta(hours=2)
    repo.save_snapshots([stale, snapshot_factory(match_id="done", status=MatchStatus.FINISHED)])
    assert repo.live_matches(timedelta(minutes=15)) == []


def test_duplicate_alert_is_rejected(repo):
    assert repo.save_alert(make_alert()) is True
    assert repo.save_alert(make_alert(message="again")) is False
    assert len(repo.recent_alerts()) == 1


def test_sent_alert_keys(repo):
    repo.save_alert(make_alert())
    repo.save_alert(make_alert(team="Away FC"))
    assert sorted(repo.sent_alert_keys()) == [("Shots", "m1", "Away FC"), ("Shots", "m1", "Home FC")]


def test_recent_alerts_newest_first(repo):
    now = datetime.now(UTC)
    repo.save_alert(make_alert(team="A", created_at=now - timedelta(minutes=5)))
    repo.save_alert(make_alert(team="B", created_at=now))
    assert [a.team for a in repo.recent_alerts()] == ["B", "A"]
