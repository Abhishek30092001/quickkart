"""Scheduled data refresh: a plain asyncio loop (no extra infra). Swap for Celery/APScheduler/cron
in production – `refresh_prices()` is the single entry point either way."""
import asyncio
import logging

from .config import settings
from .db import SessionLocal
from .scrapers.http_json import HttpJsonSource
from .scrapers.mock import MockSource
from .services.ingest import run_source

log = logging.getLogger("scheduler")


def build_sources():
    sources = []
    for name in settings.PRICE_SOURCES:
        if name == "mock":
            sources.append(MockSource(jitter=True))
        elif name == "feed" and settings.PRICE_FEED_URL:
            # One feed URL per platform, e.g. https://partner.example/feeds/blinkit.json
            sources.append(HttpJsonSource(settings.PRICE_FEED_URL, platform="blinkit",
                                          api_key=settings.PRICE_FEED_API_KEY))
        else:
            log.warning("unknown/unconfigured price source %r", name)
    return sources


def refresh_prices() -> list[dict]:
    results = []
    for src in build_sources():
        with SessionLocal() as db:
            run = run_source(db, src)
            results.append({"source": run.source, "records": run.records, "errors": run.errors, "message": run.message})
    return results


async def loop():
    interval = settings.REFRESH_INTERVAL_MINUTES * 60
    while True:
        await asyncio.sleep(interval)
        try:
            log.info("refresh: %s", await asyncio.to_thread(refresh_prices))
        except Exception:  # noqa: BLE001
            log.exception("refresh crashed; will retry next interval")
