# Live Match Alerts

![CI](https://github.com/Bmunias/match-alerts/actions/workflows/ci.yml/badge.svg)

A Python data pipeline that polls live football statistics from [API-Football](https://www.api-football.com), stores every snapshot in PostgreSQL, evaluates configurable threshold rules, and sends real-time alerts to Discord. A FastAPI service exposes the stored data over a REST API.

## Architecture

```
               ┌──────────────┐
 API-Football ─►  providers/  │  fetch live fixtures + statistics (retries, quota guard)
               └──────┬───────┘
                      ▼
               ┌──────────────┐        ┌──────────────┐
               │  pipeline.py ├───────►│   storage/   │──► PostgreSQL
               └──────┬───────┘        └──────▲───────┘
                      ▼                       │
               ┌──────────────┐        ┌──────┴───────┐
               │  analysis/   │        │    api/      │──► GET /alerts, /matches/live, ...
               │ rules+engine │        │  (FastAPI)   │
               └──────┬───────┘        └──────────────┘
                      ▼
               ┌──────────────┐
               │notifications/│──► Discord webhook
               └──────────────┘
```

| Module | Responsibility |
|---|---|
| `providers/` | `StatsProvider` interface. `ApiFootballProvider` (live data, exponential-backoff retries, daily quota tracking) and `MockProvider` (simulated matches for development). JSON mapping lives in `api_football_parser.py` so it is tested against saved responses. |
| `analysis/` | `ThresholdRule` (stat, operator, value, side, minimum minute) loaded and validated from `config/rules.yaml`. `AlertEngine` evaluates all rules and deduplicates. |
| `storage/` | SQLAlchemy models and a `Repository` for snapshots and alerts. A unique constraint guarantees each alert is stored once, and sent alerts are reloaded on startup so a restart never re-sends them. |
| `api/` | FastAPI app: `/health`, `/alerts`, `/matches/live`, `/matches/{id}/history`. Interactive docs at `/docs`. |
| `notifications/` | `Notifier` interface. `DiscordNotifier` (embeds, retries) and `ConsoleNotifier`. |
| `pipeline.py` | Fetch → store → analyze → notify → sleep. A failing API call, database write or webhook is logged and never stops the loop. |

## Alert rules

Rules are configuration, not code. Example from `config/rules.yaml`:

```yaml
- name: Shot pressure
  stat: shots_on_target
  operator: ">="
  value: 6
  side: either
  message: "{team} has {value} shots on target by minute {minute}"
```

Available stats: `goals`, `shots`, `shots_on_target`, `possession_pct`, `corners`, `fouls`, `yellow_cards`, `red_cards`. Invalid stats or operators fail at startup.

## Running locally

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pip install -e .
cp .env.example .env

python -m match_alerts               # pipeline (mock data, SQLite)
uvicorn match_alerts.api.app:create_app --factory --reload   # API on http://localhost:8000/docs
pytest                               # test suite
```

To use live data, set `PROVIDER=api_football` and `API_FOOTBALL_KEY` in `.env`. To receive Discord alerts, set `DISCORD_WEBHOOK_URL`.

## Running with Docker

```bash
cp .env.example .env
docker compose up --build
```

This starts PostgreSQL, the pipeline and the API (port 8000).

## API quota

The free API-Football plan allows 100 requests per day. Each poll costs one request for the live fixture list plus one per tracked match, so usage is controlled by `POLL_INTERVAL_SECONDS`, `MAX_MATCHES` and `LEAGUE_IDS`. The provider reads the remaining quota from the response headers and stops polling once it drops below `MIN_REQUESTS_REMAINING`.

## Tests

The suite runs without network access or a database server: HTTP calls are mocked with `respx`, the API-Football mapping is tested against saved JSON responses, and storage/API tests use in-memory SQLite. GitHub Actions runs linting and tests on every push.
