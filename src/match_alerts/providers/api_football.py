"""HTTP client for API-Football v3 (https://www.api-football.com)."""
from __future__ import annotations

import logging
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from match_alerts.models import MatchSnapshot
from match_alerts.providers.api_football_parser import parse_fixture
from match_alerts.providers.base import StatsProvider

logger = logging.getLogger(__name__)


class QuotaExhaustedError(RuntimeError):
    """Raised when the daily request quota is nearly used up."""


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code >= 500


class ApiFootballProvider(StatsProvider):
    """Fetches live fixtures, then statistics for each one.

    Each poll costs 1 request for the live fixture list plus 1 per match tracked,
    so MAX_MATCHES and the poll interval decide how long the daily quota lasts.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://v3.football.api-sports.io",
        league_ids: list[int] | None = None,
        max_matches: int = 3,
        min_requests_remaining: int = 5,
        client: httpx.Client | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("API_FOOTBALL_KEY is required when PROVIDER=api_football")
        self._client = client or httpx.Client(
            base_url=base_url, headers={"x-apisports-key": api_key}, timeout=10.0
        )
        self._league_ids = set(league_ids or [])
        self._max_matches = max_matches
        self._min_remaining = min_requests_remaining
        self.requests_remaining: int | None = None

    @retry(
        retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    def _request(self, path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        if self.requests_remaining is not None and self.requests_remaining <= self._min_remaining:
            raise QuotaExhaustedError(f"Only {self.requests_remaining} API requests left today")

        response = self._client.get(path, params=params)
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            if not _is_retryable(exc):
                raise httpx.HTTPError(str(exc)) from exc  # 4xx: don't retry
            raise

        remaining = response.headers.get("x-ratelimit-requests-remaining")
        if remaining is not None and remaining.isdigit():
            self.requests_remaining = int(remaining)

        body = response.json()
        # API-Football reports problems like a bad key in "errors" with a 200 status.
        if body.get("errors"):
            raise httpx.HTTPError(f"API-Football error: {body['errors']}")
        return list(body.get("response", []))

    def fetch_live_matches(self) -> list[MatchSnapshot]:
        fixtures = self._request("/fixtures", {"live": "all"})
        if self._league_ids:
            fixtures = [f for f in fixtures if f["league"]["id"] in self._league_ids]

        snapshots = []
        for fixture in fixtures[: self._max_matches]:
            fixture_id = fixture["fixture"]["id"]
            try:
                statistics = self._request("/fixtures/statistics", {"fixture": fixture_id})
                snapshots.append(parse_fixture(fixture, statistics))
            except QuotaExhaustedError:
                raise
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                logger.warning("Skipping fixture %s: %s", fixture_id, exc)
        logger.info(
            "Fetched %d of %d live fixtures (%s requests left today)",
            len(snapshots), len(fixtures), self.requests_remaining,
        )
        return snapshots

    def close(self) -> None:
        self._client.close()
