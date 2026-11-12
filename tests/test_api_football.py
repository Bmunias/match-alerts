import json
from pathlib import Path

import pytest

httpx = pytest.importorskip("httpx")
respx = pytest.importorskip("respx")

from match_alerts.providers.api_football import (  # noqa: E402
    ApiFootballProvider,
    QuotaExhaustedError,
)

BASE = "https://v3.football.api-sports.io"
FIXTURES = Path(__file__).parent / "fixtures"


def body(name):
    return json.loads((FIXTURES / name).read_text())


def provider(**kwargs):
    return ApiFootballProvider(api_key="test-key", base_url=BASE, **kwargs)


@respx.mock
def test_fetches_fixtures_then_statistics():
    respx.get(f"{BASE}/fixtures").mock(
        return_value=httpx.Response(200, json=body("live_fixtures.json"),
                                    headers={"x-ratelimit-requests-remaining": "80"}))
    stats = respx.get(f"{BASE}/fixtures/statistics").mock(
        return_value=httpx.Response(200, json=body("fixture_statistics.json"),
                                    headers={"x-ratelimit-requests-remaining": "79"}))

    snapshots = provider(max_matches=1).fetch_live_matches()

    assert [s.home.name for s in snapshots] == ["Arsenal"]
    assert stats.call_count == 1
    assert respx.calls[0].request.headers["x-apisports-key"] == "test-key"


@respx.mock
def test_league_filter():
    respx.get(f"{BASE}/fixtures").mock(return_value=httpx.Response(200, json=body("live_fixtures.json")))
    respx.get(f"{BASE}/fixtures/statistics").mock(return_value=httpx.Response(200, json={"response": []}))
    snapshots = provider(league_ids=[253]).fetch_live_matches()
    assert [s.home.name for s in snapshots] == ["CF Montreal"]


@respx.mock
def test_stops_when_quota_is_low():
    respx.get(f"{BASE}/fixtures").mock(
        return_value=httpx.Response(200, json=body("live_fixtures.json"),
                                    headers={"x-ratelimit-requests-remaining": "3"}))
    with pytest.raises(QuotaExhaustedError):
        provider(min_requests_remaining=5).fetch_live_matches()


@respx.mock
def test_api_errors_in_body_raise():
    respx.get(f"{BASE}/fixtures").mock(
        return_value=httpx.Response(200, json={"errors": {"token": "Invalid key"}, "response": []}))
    with pytest.raises(httpx.HTTPError):
        provider().fetch_live_matches()


def test_requires_api_key():
    with pytest.raises(ValueError):
        ApiFootballProvider(api_key="")
