import pytest

httpx = pytest.importorskip("httpx")
respx = pytest.importorskip("respx")

from match_alerts.models import Alert  # noqa: E402
from match_alerts.notifications.discord import DiscordNotifier  # noqa: E402

WEBHOOK = "https://discord.com/api/webhooks/test/token"
ALERT = Alert(rule_name="Shots", match_id="m1", team="Home FC", message="Home FC: 6 shots", minute=40)


@respx.mock
def test_posts_embed_to_webhook():
    route = respx.post(WEBHOOK).mock(return_value=httpx.Response(204))
    DiscordNotifier(WEBHOOK).send(ALERT)
    assert route.called
    body = route.calls.last.request.read()
    assert b"Home FC: 6 shots" in body


@respx.mock
def test_raises_after_retries_on_server_error():
    respx.post(WEBHOOK).mock(return_value=httpx.Response(500))
    with pytest.raises(httpx.HTTPStatusError):
        DiscordNotifier(WEBHOOK).send(ALERT)
