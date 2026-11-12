import pytest
from pydantic import ValidationError

from match_alerts.analysis.rules import ThresholdRule, load_rules


def rule(**overrides):
    base = {"name": "Shots", "stat": "shots_on_target", "operator": ">=", "value": 5}
    return ThresholdRule(**{**base, **overrides})


def test_fires_when_threshold_met(snapshot_factory):
    alerts = rule().evaluate(snapshot_factory(home={"shots_on_target": 5}))
    assert [a.team for a in alerts] == ["Home FC"]


def test_does_not_fire_below_threshold(snapshot_factory):
    assert rule().evaluate(snapshot_factory(home={"shots_on_target": 4})) == []


def test_either_side_can_fire_for_both_teams(snapshot_factory):
    snap = snapshot_factory(home={"shots_on_target": 6}, away={"shots_on_target": 7})
    assert {a.team for a in rule().evaluate(snap)} == {"Home FC", "Away FC"}


def test_side_restricts_to_one_team(snapshot_factory):
    snap = snapshot_factory(home={"shots_on_target": 6}, away={"shots_on_target": 7})
    assert [a.team for a in rule(side="away").evaluate(snap)] == ["Away FC"]


def test_min_minute_is_respected(snapshot_factory):
    snap = snapshot_factory(minute=10, home={"shots_on_target": 9})
    assert rule(min_minute=20).evaluate(snap) == []


def test_message_is_formatted(snapshot_factory):
    alert = rule(message="{team} has {value} by {minute}").evaluate(
        snapshot_factory(minute=33, home={"shots_on_target": 5})
    )[0]
    assert alert.message == "Home FC has 5 by 33"


def test_unknown_operator_rejected():
    with pytest.raises(ValidationError):
        rule(operator="=>")


def test_unknown_stat_rejected():
    with pytest.raises(ValidationError):
        rule(stat="shots_on_targett")


def test_load_rules_from_project_config():
    rules = load_rules("config/rules.yaml")
    assert len(rules) >= 1
    assert all(isinstance(r, ThresholdRule) for r in rules)
