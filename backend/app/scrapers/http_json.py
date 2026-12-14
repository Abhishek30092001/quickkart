"""Generic client for a *permitted* JSON product feed / partner API.

Demonstrates the resilience patterns the assignment asks for:
  - requests-style HTTP with timeouts and an identifying User-Agent
  - pagination (page numbers *or* next-cursor)
  - client-side rate limiting (min interval between calls)
  - retry with exponential backoff + jitter on 429/5xx/network errors, honouring Retry-After
  - schema-tolerant JSON parsing: one malformed record is skipped, not fatal

Blinkit / Zepto do not publish a public pricing API. Their terms prohibit scraping and they sit behind
bot protection which this project deliberately does NOT try to defeat. Use a partner/affiliate feed,
a licensed data provider, or data exported by the platform, and point PRICE_FEED_URL at it.
"""
import logging
import random
import time
from decimal import Decimal, InvalidOperation
from typing import Callable, Iterable

import httpx

from ..services.ingest import RawOffer

log = logging.getLogger("feed")
RETRY_STATUS = {429, 500, 502, 503, 504}


def default_parse(rec: dict, platform: str) -> RawOffer:
    """Maps a typical feed record. Override per provider via `parser=`."""
    return RawOffer(
        platform=platform,
        title=rec["name"],
        price=Decimal(str(rec["price"])),
        mrp=Decimal(str(rec["mrp"])) if rec.get("mrp") is not None else None,
        in_stock=bool(rec.get("in_stock", rec.get("available", True))),
        delivery_minutes=rec.get("eta_minutes"),
        image_url=rec.get("image", ""),
        url=rec.get("url", ""),
        brand=rec.get("brand", ""),
        category=rec.get("category", ""),
    )


class HttpJsonSource:
    def __init__(self, url: str, platform: str, api_key: str = "", *, name: str = "feed",
                 page_size: int = 100, max_pages: int = 200, min_interval: float = 1.0,
                 max_retries: int = 4, backoff: float = 1.0,
                 parser: Callable[[dict, str], RawOffer] = default_parse,
                 client: httpx.Client | None = None, sleep: Callable[[float], None] = time.sleep):
        self.name, self.url, self.platform = name, url, platform
        self.page_size, self.max_pages, self.min_interval = page_size, max_pages, min_interval
        self.max_retries, self.backoff, self.parser, self.sleep = max_retries, backoff, parser, sleep
        headers = {"User-Agent": "bpower-price-compare/1.0 (+contact: set-in-env)", "Accept": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        self.client = client or httpx.Client(headers=headers, timeout=15.0)
        self._last_call = 0.0

    # -- HTTP with rate limit + retry
    def _get(self, params: dict) -> dict:
        for attempt in range(self.max_retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last_call)
            if wait > 0:
                self.sleep(wait)
            self._last_call = time.monotonic()
            try:
                r = self.client.get(self.url, params=params)
            except httpx.TransportError as e:
                log.warning("network error %s (attempt %d)", e, attempt + 1)
                delay = self.backoff * 2 ** attempt + random.random()
            else:
                if r.status_code < 400:
                    return r.json()
                if r.status_code not in RETRY_STATUS:
                    r.raise_for_status()                      # 4xx (auth, not found): retrying won't help
                try:
                    delay = float(r.headers.get("Retry-After", ""))
                except ValueError:                             # absent, or an HTTP-date
                    delay = self.backoff * 2 ** attempt
                delay += random.random()
                log.warning("HTTP %s, backing off %.1fs", r.status_code, delay)
            if attempt == self.max_retries:
                raise RuntimeError(f"giving up after {self.max_retries + 1} attempts")
            self.sleep(delay)
        raise AssertionError("unreachable")

    # -- pagination
    def fetch(self) -> Iterable[RawOffer]:
        cursor, page = None, 1
        while page <= self.max_pages:
            params = {"limit": self.page_size, **({"cursor": cursor} if cursor else {"page": page})}
            data = self._get(params)
            records = data if isinstance(data, list) else data.get("items", [])
            for rec in records:
                try:
                    yield self.parser(rec, self.platform)
                except (KeyError, InvalidOperation, TypeError, ValueError) as e:
                    log.warning("skipping malformed record %r: %s", rec, e)
            cursor = data.get("next_cursor") if isinstance(data, dict) else None
            if not records or (not cursor and len(records) < self.page_size):
                return
            page += 1
