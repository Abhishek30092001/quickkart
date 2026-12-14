"""A small "quick-commerce store" that we own, so data extraction can be demonstrated end to end without
touching anyone else's site. It behaves like a real target: paginated JSON API, rate limiting (429 +
Retry-After), server-rendered HTML, a JavaScript-rendered page with "Load more", and robots.txt rules.
"""
import json
import time
from collections import deque
from html import escape

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse

from ..scrapers.mock import MockSource

router = APIRouter(include_in_schema=False)
PLATFORMS = ("blinkit", "zepto")
RATE_LIMIT, WINDOW = 4, 1.0                       # requests per second per platform
_hits: dict[str, deque] = {p: deque() for p in PLATFORMS}


def _products(platform: str) -> list[dict]:
    if platform not in PLATFORMS:
        raise HTTPException(404, "Unknown demo store")
    return [{"name": o.title, "price": float(o.price), "mrp": float(o.mrp), "in_stock": o.in_stock,
             "eta_minutes": o.delivery_minutes, "image": o.image_url, "category": o.category, "url": o.url}
            for o in MockSource().fetch() if o.platform == platform]


@router.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return "User-agent: *\nAllow: /demo-store/\nDisallow: /demo-store/private/\nDisallow: /api/\n"


@router.get("/demo-store/private/prices", response_class=HTMLResponse)
def private():
    return "<p>Disallowed by robots.txt - a well-behaved crawler never requests this page.</p>"


@router.get("/demo-store/{platform}/api/products")
def api_products(platform: str, page: int = Query(1, ge=1), limit: int = Query(12, ge=1, le=100), cursor: str | None = None):
    rows = _products(platform)
    hits, now = _hits[platform], time.monotonic()
    while hits and now - hits[0] > WINDOW:
        hits.popleft()
    if len(hits) >= RATE_LIMIT:
        return JSONResponse({"detail": "Too many requests"}, status_code=429, headers={"Retry-After": "1"})
    hits.append(now)
    start = int(cursor) if cursor and cursor.isdigit() else (page - 1) * limit
    end = start + limit
    return {"items": rows[start:end], "next_cursor": str(end) if end < len(rows) else None}


def _card(p: dict) -> str:
    return (f'<div data-product class="card{"" if p["in_stock"] else " out-of-stock"}" data-eta="{p["eta_minutes"]}" '
            f'data-category="{escape(p["category"])}"><img src="{escape(p["image"])}" width="80" alt="">'
            f'<div class="title">{escape(p["name"])}</div><span data-price="{p["price"]}">₹{p["price"]:g}</span> '
            f'<s class="mrp">₹{p["mrp"]:g}</s></div>')


def _page(title: str, body: str) -> str:
    return (f'<!doctype html><meta charset="utf-8"><title>{title}</title><style>body{{font-family:sans-serif}}'
            '.g{display:flex;flex-wrap:wrap;gap:8px}.card{border:1px solid #ddd;border-radius:8px;padding:8px;width:160px}'
            f'.out-of-stock{{opacity:.4}}</style><h1>{title}</h1>{body}')


@router.get("/demo-store/{platform}/html", response_class=HTMLResponse)
def html_listing(platform: str, page: int = Query(1, ge=1)):
    rows, size = _products(platform), 20
    nxt = f'<a rel="next" href="?page={page + 1}">Next page</a>' if page * size < len(rows) else ""
    return _page(f"Demo {platform.title()} store", f'<div class="g">{"".join(map(_card, rows[(page - 1) * size: page * size]))}</div>{nxt}')


@router.get("/demo-store/{platform}/app", response_class=HTMLResponse)
def js_listing(platform: str):
    """Products only exist after JavaScript runs - plain HTTP + BeautifulSoup sees an empty page."""
    _products(platform)                                  # 404 for unknown platforms
    script = '''<div class="g" id="g"></div><button id="load-more" hidden>Load more</button><script>
const platform = __P__, grid = document.getElementById('g'), more = document.getElementById('load-more');
let cursor = null;
async function load() {
  more.hidden = true;
  const r = await fetch(`/demo-store/${platform}/api/products?limit=12` + (cursor ? `&cursor=${cursor}` : ''));
  if (r.status === 429) return setTimeout(load, 1000);
  const data = await r.json();
  for (const p of data.items) {
    const d = document.createElement('div');
    d.dataset.product = ''; d.dataset.eta = p.eta_minutes; d.dataset.category = p.category;
    d.className = 'card' + (p.in_stock ? '' : ' out-of-stock');
    d.innerHTML = '<img width="80" alt=""><div class="title"></div><span data-price></span> <s class="mrp"></s>';
    d.querySelector('img').src = p.image; d.querySelector('.title').textContent = p.name;
    d.querySelector('[data-price]').dataset.price = p.price; d.querySelector('[data-price]').textContent = '₹' + p.price;
    d.querySelector('.mrp').textContent = '₹' + p.mrp; grid.append(d);
  }
  cursor = data.next_cursor; more.hidden = !cursor;
}
more.onclick = load; load();
</script>'''.replace("__P__", json.dumps(platform))
    return _page(f"Demo {platform.title()} app", script)
