"""Scheduled data refresh: a plain asyncio loop (no extra infra). Swap for Celery/APScheduler/cron
in production – `refresh_prices()` is the single entry point either way."""
import asyncio
import logging

from .config import settings
from .db import SessionLocal
from .scrapers.http_json import HttpJsonSource
from .scrapers.mock import MockSource
from .services import mandi, observed
from .services.ingest import run_source
from .services.publish import publish

log = logging.getLogger("scheduler")


def build_sources():
    sources = []
    for name in settings.PRICE_SOURCES:
        if name == "mock":
            sources.append(MockSource(jitter=True))
        elif name == "feed" and settings.PRICE_FEEDS:
            sources.extend(HttpJsonSource(url, platform=platform, api_key=settings.PRICE_FEED_API_KEY, name=f"feed:{platform}")
                           for platform, url in settings.PRICE_FEEDS.items())
        elif name != "open_prices":            # handled by sync_observed()
            log.warning("unknown/unconfigured price source %r", name)
    return sources


def _summary(run) -> dict:
    return {"source": run.source, "records": run.records, "errors": run.errors, "message": run.message}


def sync_observed(force: bool = False) -> list[dict] | None:
    with SessionLocal() as db:
        runs = [observed.sync(db, force=force), mandi.sync(db, force=force)]
        if settings.REAL_CATALOGUE:
            publish(db)
        return [_summary(r) for r in runs if r] or None


def refresh_prices() -> list[dict]:
    results = []
    for src in build_sources():
        with SessionLocal() as db:
            run = run_source(db, src)
            results.append(_summary(run))
    if "open_prices" in settings.PRICE_SOURCES:
        results += sync_observed() or []
    return results


async def loop():
    interval = settings.REFRESH_INTERVAL_MINUTES * 60
    if "open_prices" in settings.PRICE_SOURCES:        # first download right after start, in the background
        try:
            log.info("real prices: %s", await asyncio.to_thread(sync_observed))
        except Exception:  # noqa: BLE001
            log.exception("real price sync crashed")
    while True:
        await asyncio.sleep(interval)
        try:
            log.info("refresh: %s", await asyncio.to_thread(refresh_prices))
        except Exception:  # noqa: BLE001
            log.exception("refresh crashed; will retry next interval")
