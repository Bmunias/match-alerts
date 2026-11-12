"""REST API over the stored snapshots and alerts.

Run with:  uvicorn match_alerts.api.app:create_app --factory --port 8000
Interactive docs are served at /docs.
"""
from __future__ import annotations

from datetime import timedelta

from fastapi import Depends, FastAPI, HTTPException, Query, Request

from match_alerts.models import Alert, MatchSnapshot
from match_alerts.storage import Repository


def create_app(repository: Repository | None = None) -> FastAPI:
    app = FastAPI(
        title="Live Match Alerts API",
        description="Live match statistics and the alerts generated from them.",
        version="1.0.0",
    )
    if repository is None:
        from match_alerts.config import get_settings

        repository = Repository(get_settings().database_url)
    app.state.repository = repository

    def get_repository(request: Request) -> Repository:
        return request.app.state.repository

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/alerts", response_model=list[Alert])
    def list_alerts(
        limit: int = Query(50, ge=1, le=500),
        repo: Repository = Depends(get_repository),
    ) -> list[Alert]:
        return repo.recent_alerts(limit)

    @app.get("/matches/live", response_model=list[MatchSnapshot])
    def live_matches(
        max_age_minutes: int = Query(15, ge=1, le=240),
        repo: Repository = Depends(get_repository),
    ) -> list[MatchSnapshot]:
        return repo.live_matches(timedelta(minutes=max_age_minutes))

    @app.get("/matches/{match_id}/history", response_model=list[MatchSnapshot])
    def match_history(match_id: str, repo: Repository = Depends(get_repository)) -> list[MatchSnapshot]:
        history = repo.match_history(match_id)
        if not history:
            raise HTTPException(status_code=404, detail=f"No data for match {match_id}")
        return history

    return app
