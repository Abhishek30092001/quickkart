"""Demonstrates data collection three ways against our own demo store (start the app first).

    python tools/demo_extraction.py                       # show what each method extracts
    python tools/demo_extraction.py --save                # also ingest into the database
    python tools/demo_extraction.py --channel msedge      # use installed Edge instead of Playwright's Chromium
"""
import argparse
import logging
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.scrapers.browser import PlaywrightSource, robots_allows  # noqa: E402
from app.scrapers.html_parse import parse_listing_html  # noqa: E402
from app.scrapers.http_json import HttpJsonSource  # noqa: E402


def from_html(url: str, platform: str):
    """requests-style fetch + BeautifulSoup, following rel=next pagination."""
    offers = []
    with httpx.Client(timeout=15) as client:
        while url and robots_allows(url):
            html = client.get(url).raise_for_status().text
            offers += parse_listing_html(html, platform)
            nxt = BeautifulSoup(html, "html.parser").select_one("a[rel=next]")
            url = urljoin(url, nxt["href"]) if nxt else None
            time.sleep(0.2)
    return offers


class Collected:
    """Wrap a ready list so it can go through the normal ingestion pipeline."""
    def __init__(self, name, offers):
        self.name, self.offers = name, offers

    def fetch(self):
        return self.offers


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--channel", default=None, help="msedge or chrome")
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args()
    if args.save:
        from app.config import settings
        if "mock" not in settings.PRICE_SOURCES:
            ap.error("--save would put the demo store's made-up prices into your real catalogue (set PRICE_SOURCES=mock to try it)")
    logging.basicConfig(level=logging.WARNING, format="     [%(name)s] %(message)s")
    logging.getLogger("httpx").setLevel(logging.ERROR)

    private = f"{args.base}/demo-store/private/prices"
    print(f"robots.txt check for {private}: {'allowed' if robots_allows(private) else 'DISALLOWED - skipped'}")
    for platform in ("blinkit", "zepto"):
        print(f"\n=== {platform} ===")
        root = f"{args.base}/demo-store/{platform}"
        methods = {
            "JSON API (pagination + 429 backoff)": lambda: list(HttpJsonSource(f"{root}/api/products", platform, page_size=10, min_interval=0.05).fetch()),
            "HTML + BeautifulSoup": lambda: from_html(f"{root}/html", platform),
            "Playwright (JavaScript page)": lambda: PlaywrightSource(f"{root}/app", platform, channel=args.channel).fetch(),
        }
        for label, method in methods.items():
            start = time.time()
            try:
                offers = method()
            except Exception as e:  # noqa: BLE001 - keep demonstrating the other methods
                print(f"  {label}: failed - {str(e).splitlines()[0]}")
                continue
            sample = ", ".join(f"{o.title} Rs {o.price:g}" for o in offers[:3])
            print(f"  {label}: {len(offers)} offers in {time.time() - start:.1f}s  e.g. {sample}")
            if args.save:
                from app.db import SessionLocal
                from app.services.ingest import run_source
                with SessionLocal() as db:
                    run = run_source(db, Collected(f"demo:{platform}", offers))
                print(f"     saved: {run.records} records, {run.errors} errors")


if __name__ == "__main__":
    main()
