import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")

from fastapi.testclient import TestClient  # noqa: E402

from match_alerts.api.app import create_app  # noqa: E402
from match_alerts.models import Alert  # noqa: E402
from match_alerts.storage import Repository  # noqa: E402


@pytest.fixture
def repo():
    repository = Repository("sqlite://")
    yield repository
    repository.close()


@pytest.fixture
def client(repo):
    return TestClient(create_app(repo))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_alerts_endpoint(client, repo):
    repo.save_alert(Alert(rule_name="Shots", match_id="m1", team="Home FC", message="6 shots", minute=40))
    body = client.get("/alerts").json()
    assert len(body) == 1
    assert body[0]["message"] == "6 shots"


def test_alerts_limit_is_validated(client):
    assert client.get("/alerts?limit=0").status_code == 422


def test_live_matches_endpoint(client, repo, snapshot_factory):
    repo.save_snapshots([snapshot_factory(match_id="m1", home={"corners": 5})])
    body = client.get("/matches/live").json()
    assert body[0]["match_id"] == "m1"
    assert body[0]["home"]["corners"] == 5


def test_match_history_404_for_unknown_match(client):
    assert client.get("/matches/nope/history").status_code == 404
