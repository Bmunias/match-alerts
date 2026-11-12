from match_alerts.analysis import AlertEngine, ThresholdRule
from match_alerts.models import MatchStatus

RULE = ThresholdRule(name="Corners", stat="corners", operator=">=", value=3)


def test_alert_sent_only_once_per_match_and_team(snapshot_factory):
    engine = AlertEngine([RULE])
    first = engine.process([snapshot_factory(home={"corners": 3})])
    second = engine.process([snapshot_factory(home={"corners": 4})])
    assert len(first) == 1
    assert second == []


def test_same_rule_fires_separately_for_different_matches(snapshot_factory):
    engine = AlertEngine([RULE])
    alerts = engine.process([
        snapshot_factory(match_id="a", home={"corners": 3}),
        snapshot_factory(match_id="b", home={"corners": 3}),
    ])
    assert {a.match_id for a in alerts} == {"a", "b"}


def test_finished_matches_are_ignored(snapshot_factory):
    engine = AlertEngine([RULE])
    snap = snapshot_factory(status=MatchStatus.FINISHED, home={"corners": 10})
    assert engine.process([snap]) == []
