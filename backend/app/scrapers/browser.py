"""Playwright source for JavaScript-rendered pages where automation is PERMITTED.

Guard rails, on purpose: robots.txt is checked first; a 401/403/429 or a CAPTCHA/challenge stops the run.
There is no stealth, proxy rotation or challenge solving. Requires `pip install -r requirements-scraper.txt`
(and `playwright install chromium`, or set channel="msedge"/"chrome" to use an installed browser).
"""
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx

from ..services.ingest import RawOffer
from .html_parse import parse_listing_html

USER_AGENT = "bpower-price-compare/1.0"


def robots_allows(url: str, agent: str = USER_AGENT) -> bool:
    try:
        r = httpx.get(urljoin(url, "/robots.txt"), headers={"User-Agent": agent}, timeout=10, follow_redirects=True)
    except httpx.HTTPError:
        return False                       # cannot verify -> do not crawl
    if r.status_code == 404:
        return True
    if r.status_code != 200:
        return False
    rules = RobotFileParser()
    rules.parse(r.text.splitlines())
    return rules.can_fetch(agent, url)


class PlaywrightSource:
    def __init__(self, url: str, platform: str, *, name: str = "browser", channel: str | None = None,
                 max_pages: int = 30, delay: float = 0.5):
        self.url, self.platform, self.name = url, platform, name
        self.channel, self.max_pages, self.delay = channel, max_pages, delay
        self.api_calls: list[str] = []     # JSON endpoints the page called: useful for API response analysis

    def fetch(self) -> list[RawOffer]:
        if not robots_allows(self.url):
            raise PermissionError(f"robots.txt does not allow {self.url}")
        from playwright.sync_api import sync_playwright   # optional dependency

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, **({"channel": self.channel} if self.channel else {}))
            try:
                page = browser.new_page(user_agent=USER_AGENT)
                page.on("response", lambda r: self.api_calls.append(r.url)
                        if "json" in r.headers.get("content-type", "") else None)
                response = page.goto(self.url, wait_until="networkidle")
                if response is None or response.status >= 400 or page.locator("iframe[src*='captcha'], #challenge-form").count():
                    raise PermissionError("the site refused or challenged automated access - stopping")
                page.wait_for_selector("[data-product]")
                more = page.locator("#load-more")
                for _ in range(self.max_pages):
                    if not more.is_visible():
                        break
                    before = page.locator("[data-product]").count()
                    more.click()
                    page.wait_for_function("n => document.querySelectorAll('[data-product]').length > n", arg=before)
                    page.wait_for_timeout(self.delay * 1000)        # be gentle
                return parse_listing_html(page.content(), self.platform)
            finally:
                browser.close()
