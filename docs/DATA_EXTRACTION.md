# Collecting Blinkit / Zepto prices – approach

## Position
Blinkit and Zepto have no public pricing API, their terms prohibit automated collection, and prices are
**per-location** (dark-store / pincode) and change by the minute behind Cloudflare-style bot protection.
This project **does not bypass bot protection, CAPTCHAs or ToS** – that is a legal/reliability dead end
(IP bans, breakage every deploy, possible liability). What I would do instead, in order of preference:

1. **Partner / affiliate / licensed data feed** (platform programme or a data vendor). Stable, legal, has EANs.
2. **Merchant-side data**: sellers on those platforms export their own price lists (CSV/API) → `HttpJsonSource`.
3. **User-contributed prices** (browser extension / app that records what the user sees on their own session).
4. **Browser automation (Playwright) only where the site's terms/robots permit it** – e.g. a retailer who
   allows it, or your own staging site. Low rate, identified User-Agent, no evasion.

## Real data: Open Prices
What the sites themselves do not allow (checked December 2026):

- **Blinkit** terms prohibit "any use of data mining, robots, or similar data gathering and extraction tools",
  including for product listings and prices.
- **Zepto** `robots.txt` allows product pages, but an identified automated request gets an AWS WAF challenge
  (`202`, `x-amzn-waf-action: challenge`). Solving it would be exactly the bypass this project avoids.

So real prices come from [Open Prices](https://prices.openfoodfacts.org), an open (ODbL), crowdsourced database
with a public API, built from photos of price tags and receipts. It includes entries from Blinkit, Zepto and
Instamart. Each entry has the store's city and coordinates, which drive the location filter (city spellings are
merged, for example Gurgaon → Gurugram).

| Step | Where |
|---|---|
| Page through the API (1 request/second, retry, backoff) | `scrapers/open_prices.py`, reusing `HttpJsonSource` |
| Keep rows with a named product in INR; skip duplicates and bad records | `parse_observation` |
| Upsert by source id, drop removed rows, keep old data if the source is down | `services/observed.py` |
| Match the same product across sellers by **barcode** | `listing()` |
| Refresh at most every 12 hours | `scheduler.py`; admin `POST /api/admin/refresh-real-prices` |

In the default mode `services/publish.py` turns these observations into the comparison catalogue (one item per
barcode, latest price per platform, earlier ones as price history).

Limits: the data is as fresh as the last person who recorded it, has no stock or delivery information, and few
products have prices from more than one platform. Every price is therefore shown with its date and place.

## What is implemented (`backend/app/scrapers`)
| Skill in the brief | Where |
|---|---|
| requests/API + JSON parsing | `http_json.py` – `HttpJsonSource`, tolerant parser, malformed record skipped not fatal |
| Pagination | page-number **or** cursor (`next_cursor`), stops on empty/short page, `max_pages` guard |
| Rate limits | client-side `min_interval` between calls; honours `Retry-After` |
| Error handling | retry + exponential backoff + jitter on 429/5xx/network; 4xx fails fast; one bad row never aborts a run; every run is audited in `ingest_runs` |
| BeautifulSoup | `html_parse.py` – schema.org JSON-LD first (stable), card selectors as fallback |
| Playwright | `browser.py` – `PlaywrightSource`: checks `robots.txt`, renders the page, clicks "load more" to the end, parses the cards. Stops on 4xx or a CAPTCHA |
| Scheduled refresh | `scheduler.py` asyncio loop (`REFRESH_INTERVAL_MINUTES`), manual trigger `POST /api/admin/refresh-prices`. Swap for Celery/cron – `refresh_prices()` is the single entry point |
| Product matching | `services/matching.py` (below) |
| Delivery time as part of price | `product_prices.delivery_minutes` + `platforms.delivery_fee`; API returns `landed_price`, `fastest_platform`; sort by `fastest` |
| Price changes | `product_prices` = latest row; `price_history` appended **only on change** |

## Demo store: a target we are allowed to scrape
`routers/demo_store.py` serves a small storefront per platform so every technique can be run and explained
end to end without touching anyone else's site.

| URL | Shows |
|---|---|
| `/demo-store/{blinkit\|zepto}/api/products` | cursor pagination, `429` with `Retry-After` above 4 requests/second |
| `/demo-store/{platform}/html` | server-rendered cards with `rel=next` links → BeautifulSoup |
| `/demo-store/{platform}/app` | cards drawn by JavaScript, with a "load more" button → Playwright |
| `/robots.txt` | allows `/demo-store/`, disallows `/demo-store/private/` and `/api/` |

`tools/demo_extraction.py` runs all three against it (see the README). Which technique to choose: use a JSON API
when there is one (stable, small, structured); parse HTML when the data is in the page source; use a browser only
when JavaScript builds the page, since it is the slowest and most fragile.

## Inspecting an API
How to find and use the data call behind a page, on targets that allow it:

1. Start the app and open `http://localhost:8000/demo-store/blinkit/app`.
2. Press F12 → **Network** → filter **Fetch/XHR** → reload. The page is empty HTML; the products arrive in
   `GET /demo-store/blinkit/api/products?limit=12`.
3. In the response note the shape (`items`, `next_cursor`). Press **Load more** and see `cursor=12` added.
4. Call it directly, following `next_cursor`, and back off on `429` using `Retry-After`: this is what
   `HttpJsonSource` does.

The same steps work on the Open Prices API (documented at `https://prices.openfoodfacts.org/api/docs`), which
`scrapers/open_prices.py` uses. Do not do this against a site whose terms forbid it: an internal API is covered
by the same terms as the pages.

## Product matching
`"Amul Milk 500ml"`, `"Amul Milk (500 ml)"`, `"AMUL  Milk 500 ML"` → same item:
1. Parse size → base units (`1 kg`=1000 g, `0.5 kg` = `500g`, `2 x 250 ml` = 500 ml).
2. Brand = known-brand prefix (or first word). Remaining words → lower-cased, sorted tokens, noise removed.
3. Exact signature hit → same `catalog_item`. Else same brand **and** same size + fuzzy token similarity ≥ 0.8
   (Jaccard / subset / SequenceMatcher) → e.g. `Aashirvaad Atta 5kg` ≈ `Aashirvaad Whole Wheat Atta 5 kg`.
4. Different size ⇒ never matched (`Tata Salt 500g` ≠ `1kg`).

Limits & next steps: wrong merges are possible for same-brand same-size variants ("Gold" vs "Taaza" milk).
Production: match on **EAN/barcode first**, keep a confidence score, queue low-confidence matches for review.

## Operating it in production
Per-pincode pricing (add `location_id` to `product_prices`), per-source circuit breaker + alert when
`errors/records` spikes, staleness badge when `last_updated` > N min, cache hot searches, Postgres `pg_trgm` for search.
