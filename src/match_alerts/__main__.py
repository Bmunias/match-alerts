"""Entry point for the polling pipeline: python -m match_alerts"""
from __future__ import annotations

import logging

from match_alerts.analysis import AlertEngine, load_rules
from match_alerts.config import Settings, get_settings
from match_alerts.notifications import ConsoleNotifier, Notifier
from match_alerts.pipeline import Pipeline
from match_alerts.providers import MockProvider, StatsProvider
from match_alerts.storage import Repository


def build_provider(settings: Settings) -> StatsProvider:
    if settings.provider == "api_football":
        from match_alerts.providers.api_football import ApiFootballProvider

        return ApiFootballProvider(
            api_key=settings.api_football_key,
            base_url=settings.api_football_base_url,
            league_ids=settings.league_id_list,
            max_matches=settings.max_matches,
            min_requests_remaining=settings.min_requests_remaining,
        )
    return MockProvider()


def build_notifier(settings: Settings) -> Notifier:
    if settings.discord_webhook_url:
        from match_alerts.notifications.discord import DiscordNotifier

        return DiscordNotifier(settings.discord_webhook_url)
    return ConsoleNotifier()


def main() -> None:
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    repository = Repository(settings.database_url)
    engine = AlertEngine(load_rules(settings.rules_file), already_sent=repository.sent_alert_keys())
    pipeline = Pipeline(
        provider=build_provider(settings),
        engine=engine,
        notifier=build_notifier(settings),
        poll_interval=settings.poll_interval_seconds,
        store=repository,
    )
    pipeline.run_forever()


if __name__ == "__main__":
    main()
