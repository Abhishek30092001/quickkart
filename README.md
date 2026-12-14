# B-POWER – Quick-Commerce Price Comparison + Multi-Vendor Marketplace

One FastAPI service (REST API + static frontend) covering the assessment:

| Task | What you get |
|---|---|
| 1. Price comparison | Search, per-platform prices, discount, availability, delivery ETA, **lowest price highlighted**, last-updated, filter + sort, product matching across platforms, scheduled refresh, resilient ingestion pipeline |
| 2. Multi-vendor marketplace | Customer / Vendor / Admin roles, vendor approval, product + inventory CRUD, cart + checkout, **vendor-wise order splitting, commission, settlement** |
| 3. Backend & DB | 15 tables, REST + OpenAPI at `/docs`, JWT auth + RBAC, validation, error handling, 24 automated tests |
| 4. Delivery | Feature-wise commits, README, `.env.example` for configuration, `Dockerfile` for deployment |
| 5. Explanation | See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DATA_EXTRACTION.md](docs/DATA_EXTRACTION.md) |

## Run it

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r backend\requirements.txt
copy .env.example .env
cd backend
..\.venv\Scripts\python -m uvicorn app.main:app --reload
```
Open http://localhost:8000 (app) · http://localhost:8000/docs (interactive API docs).

Demo logins (password `Password@123`): `customer@bpower-demo.com`, `techhub@bpower-demo.com` and
`urbanstyle@bpower-demo.com` (approved vendors), `newshop@bpower-demo.com` (pending vendor), `admin@bpower-demo.com`.

## Tests
```powershell
.\.venv\Scripts\python -m pytest backend\tests -q
```

## Layout
```
backend/app/
  main.py  config.py  db.py  models.py  schemas.py  security.py  deps.py  seed.py  scheduler.py
  routers/   auth  compare  shop  vendor  admin
  services/  matching (product matching)  ingest (upsert + history)  orders (split/commission/settle)
  scrapers/  mock  http_json (API client)  html_parse (BeautifulSoup)
backend/tests/   matching, compare, ingest, marketplace
frontend/        index.html, app.js, style.css, img/  (vanilla JS, no build step; light/dark theme, 3D tilt cards)
tools/           fetch_product_images.py (product photos), gen_images.py (fallback illustrations)
docs/            ARCHITECTURE, DATA_EXTRACTION
```

## Configuration
All settings are environment variables – see `.env.example`. Secrets are never committed (`.env` is git-ignored).

## Deploy
`Dockerfile` included. Set `DATABASE_URL` to Postgres/Supabase, a real `JWT_SECRET`, `SEED_DEMO_DATA=0`,
then run on Render / Railway / Fly (`PORT` is honoured). The frontend is served by the same service.

## Product images
The demo catalogue has 59 products in 12 categories. Most have real packaging photos from
[Open Food Facts](https://world.openfoodfacts.org) (CC BY-SA), credited per image in
[frontend/img/ATTRIBUTION.md](frontend/img/ATTRIBUTION.md). Products without a usable photo fall back to
SVG illustrations (`python tools/gen_images.py`). Platform marks are styled initial badges, not the
companies' logos. Refresh missing photos with `python tools/fetch_product_images.py`.

## Honest scope notes
- **Prices are mock data by default.** Blinkit/Zepto have no public API, forbid scraping and use bot protection;
  this project does not circumvent that. It ships the full pipeline (matching, upsert, history, scheduler,
  retries) behind a `PriceSource` interface so a licensed/partner feed plugs in via `PRICE_FEED_URL`.
- Payments are a mock record (`captured`); the `payments` table is where a Razorpay/Stripe webhook would write.
- The cart lives in the browser (localStorage); the server re-validates price, stock and vendor status at checkout.
- Schema is created with `create_all` for the demo; use Alembic migrations in production.
- Not built yet: the React/Next.js frontend and mobile app (the REST API is ready for both).
