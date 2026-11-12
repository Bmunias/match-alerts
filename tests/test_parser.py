import json
from pathlib import Path

from match_alerts.models import MatchStatus
from match_alerts.providers.api_football_parser import parse_fixture, parse_status

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIXTURES / name).read_text())["response"]


def test_parses_live_fixture_with_statistics():
    fixture = load("live_fixtures.json")[0]
    snapshot = parse_fixture(fixture, load("fixture_statistics.json"))

    assert snapshot.match_id == "1208001"
    assert snapshot.league == "Premier League"
    assert snapshot.minute == 67
    assert snapshot.status is MatchStatus.LIVE
    assert snapshot.home.name == "Arsenal"
    assert snapshot.home.goals == 1
    assert snapshot.home.shots_on_target == 7
    assert snapshot.home.shots == 14
    assert snapshot.home.corners == 8
    assert snapshot.home.possession_pct == 63.0


def test_null_statistics_become_zero():
    fixture = load("live_fixtures.json")[0]
    snapshot = parse_fixture(fixture, load("fixture_statistics.json"))
    assert snapshot.home.red_cards == 0
    assert snapshot.away.red_cards == 1


def test_missing_statistics_use_defaults():
    fixture = load("live_fixtures.json")[1]
    snapshot = parse_fixture(fixture, [])
    assert snapshot.home.name == "CF Montreal"
    assert snapshot.home.shots == 0
    assert snapshot.home.possession_pct == 50.0


def test_halftime_counts_as_live():
    assert parse_status("HT") is MatchStatus.LIVE
    assert parse_status("FT") is MatchStatus.FINISHED
    assert parse_status("NS") is MatchStatus.SCHEDULED
