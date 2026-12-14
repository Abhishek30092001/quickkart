# B-POWER – Quick-Commerce Price Comparison + Multi-Vendor Marketplace

A Next.js web app on a FastAPI + SQLAlchemy backend (SQLite for development, PostgreSQL in production).

| Task | What you get |
|---|---|
| 1. Price comparison | Real recorded prices; search, product images, per-platform prices, discount, availability, delivery ETA, **lowest price highlighted**, last-updated, filter + sort, product matching across platforms, scheduled refresh |
| Real prices | Dated prices recorded by shoppers (Blinkit, Zepto, Instamart, shops) from the open Open Prices database, matched by barcode |
| Data extraction | JSON API client, BeautifulSoup and Playwright, demonstrated against a sandbox store that ships with the app |
| AI features | Smart shopping list (free text → lowest recorded price per item) and a chatbot that answers from the site's data |
| Location | Real prices by city, with "Near me" |
| Admin dashboard | Sales chart, orders, vendors, registrations, payouts, price-source health, CSV report |
| 2. Multi-vendor marketplace | Customer / Vendor / Admin roles, vendor approval, product + inventory CRUD, cart + checkout, **vendor-wise order splitting, commission, settlement** |
| 3. Backend & DB | 16 tables, REST + OpenAPI at `/docs`, JWT auth + RBAC, validation, error handling |
| 4. Delivery | `.env.example`, `Dockerfile`, `docker-compose.yml` (PostgreSQL), `render.yaml` |
| 5. Explanation | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DATA_EXTRACTION.md](docs/DATA_EXTRACTION.md) |

## Run it

Needs Python 3.12+ and Node.js 20+.

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r backend\requirements.txt
copy .env.example .env

cd frontend
npm install
npm run build        # static site in frontend/out, served by FastAPI

cd ..\backend
..\.venv\Scripts\python -m uvicorn app.main:app
```
Open http://localhost:8000 (app) · http://localhost:8000/docs (interactive API docs).

**Frontend development:** keep the API running on :8000 and run `npm run dev` in `frontend/`, then open
http://localhost:3000.

**With PostgreSQL (needs Docker):** `docker compose up --build`, then open http://localhost:8080.

Demo logins (password `Password@123`): `customer@bpower-demo.com`, `techhub@bpower-demo.com` and
`urbanstyle@bpower-demo.com` (approved vendors), `newshop@bpower-demo.com` (pending vendor), `admin@bpower-demo.com`.

## Comparison pages
Home (categories, sellers, brands, price drops) · Search with filters for sorting, seller, price, category and brand ·
Product page with every seller and the price history · Deals · Price alerts · Favourites · Basket comparison.
The city picker in the header limits prices to what was recorded there. Favourites, basket and alerts are saved in the
browser; alerts are checked when the site is opened. "Find on …" opens the seller's own search page.

## Where the prices come from
By default every comparison price is **real**: recorded by shoppers from price tags and receipts, taken from
[Open Prices](https://prices.openfoodfacts.org) (crowdsourced, ODbL licence). The server downloads them at
start-up, at most once every 12 hours, and builds the catalogue from them: one product per barcode, the latest
price per platform (Blinkit, Zepto, Swiggy Instamart, shops). The **Real prices** page lists every store and city.

Know the limits before relying on it:

- Prices are **dated observations, not live**. Some are more than a year old.
- Very few products have prices from two platforms, so there is little to compare.
- There is no delivery time, delivery fee or stock information, so none is shown.

`PRICE_SOURCES=mock` switches to made-up demo prices (with the sample products of the assignment, delivery times
and stock), which is useful for showing how comparison behaves with complete data. `PRICE_SOURCES=feed` with
`PRICE_FEEDS` reads approved partner APIs.

**Mandi prices (Kanpur).** Open Prices has nothing recorded in Kanpur, so for that city the app also downloads the
Government of India's daily market prices ([data.gov.in](https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi), GODL-India).
These are **wholesale** rates for produce and grain, shown per kg, labelled as wholesale and kept as separate products.
Set `DATA_GOV_API_KEY` to your own free key; the default is the portal's public sample key.

## Location
Open the city picker in the header, then pick a city or press **Near me**. The browser compares your position with the cities in the
data; the position is not sent to the server. The choice is also used by the chatbot.

## Chatbot
The 💬 button answers questions such as `Maggi ka rate kya hai?`. It looks up matching rows in the database and
asks the language model to answer only from them; without a model it replies from the same rows in a fixed format.
Questions are sent to the configured AI provider.

## Admin dashboard
Sign in as `admin@bpower-demo.com`. It shows the orders placed on this site. For a demonstration,
`SEED_DEMO_ORDERS=1` creates a month of made-up customers and orders (only when there are none), and the
dashboard says so.

## Data extraction demo
With the app running:
```powershell
.\.venv\Scripts\pip install -r backend\requirements-scraper.txt
.\.venv\Scripts\python -m playwright install chromium        # or add --channel msedge below to use Edge
.\.venv\Scripts\python tools\demo_extraction.py --save
```
It collects the same prices three ways (paginated JSON API with rate limiting, server-rendered HTML,
JavaScript-rendered page), skips a path that `robots.txt` disallows, and with `--save` loads the result into the
database. Saving needs `PRICE_SOURCES=mock`, because the demo store's prices are made up.

## Smart shopping list
Open **Smart list** and type something like `2 milk, atta, tata salt, 4 maggi and toothpaste`. It returns the
lowest recorded price for each item, with the store and date. With complete data (demo or feed) it also compares
the cheapest split, the best single app and the fastest option.

A built-in parser reads the list. To use a language model instead, set `LLM_API_URL`, `LLM_API_KEY` and
`LLM_MODEL` (any OpenAI-compatible chat endpoint, including Google Gemini's; see `.env.example`). The model only reads the text; products and prices always
come from the database. If the call fails, or after 20 calls in a minute, the built-in parser takes over.

## Layout
```
backend/app/
  main.py  config.py  db.py  models.py  schemas.py  security.py  deps.py  seed.py  scheduler.py
  routers/   auth  compare  shop  vendor  admin  assistant  chat  observed  demo_store
  services/  matching (product matching)  ingest (upsert + history)  orders (split/commission/settle)  assistant  chat  observed  dashboard
  scrapers/  mock  http_json (API client)  html_parse (BeautifulSoup)  browser (Playwright)  open_prices
frontend/
  app/          one folder per page: home, search, product, deals, alerts, favourites, basket, list, real, shop, cart,
                orders, login, vendor, admin
  components/   header, product card, app state, chatbot, location picker, price history, dashboard and charts
  lib/          API client and data-loading hook
  public/       product images, web app manifest, service worker
tools/          demo_extraction.py, fetch_product_images.py, gen_images.py
docs/           ARCHITECTURE, DATA_EXTRACTION
```

## Configuration
All settings are environment variables – see `.env.example`. Secrets are never committed (`.env` is git-ignored).

## Deploy
`render.yaml` is a Render blueprint (web service from the `Dockerfile` plus PostgreSQL). Any Docker host works:
set `DATABASE_URL`, a long random `JWT_SECRET` and, optionally, `PORT`.

`SEED_DEMO_DATA=1` creates the demo accounts above. Their password is public, so set `ADMIN_PASSWORD` to give the
admin account a private one (the Render blueprint generates it; read it under the service's **Environment** tab).
It is applied when the accounts are first created. Use demo accounts only for a demonstration.

## Mobile
The web app is responsive and installable as a Progressive Web App ("Add to home screen"; needs HTTPS or
localhost). There is no native app; a React Native client could use the same REST API.

## Product images
The demo catalogue has 59 products in 12 categories. Most have real packaging photos from
[Open Food Facts](https://world.openfoodfacts.org) (CC BY-SA), credited per image in
[frontend/public/static/img/ATTRIBUTION.md](frontend/public/static/img/ATTRIBUTION.md). Products without a usable
photo fall back to SVG illustrations (`python tools/gen_images.py`). Platform marks are styled initial badges,
not the companies' logos. Refresh missing photos with `python tools/fetch_product_images.py`.

## Honest scope notes
- **No live Blinkit or Zepto prices.** Blinkit's terms forbid automated collection and Zepto challenges automated
  clients; this project does not circumvent either. The pipeline (matching, upsert, history, scheduler, retries)
  sits behind a `PriceSource` interface, so a licensed or partner feed plugs in.
- Marketplace vendors and products are sample entries until real sellers register.
- Payments are a mock record (`captured`); the `payments` table is where a Razorpay/Stripe webhook would write.
- The cart lives in the browser (localStorage); the server re-validates price, stock and vendor status at checkout.
- Schema is created with `create_all` for the demo; use Alembic migrations in production.
- There is no automated test suite in the repository.
