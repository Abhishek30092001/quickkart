# Architecture & database

```
Browser (Next.js / React)  ──REST/JSON + JWT──►  FastAPI  ──SQLAlchemy──►  SQLite (dev) / PostgreSQL / Supabase
                                                  │
                      scheduler (asyncio) ──► PriceSource(s) ──► matching ──► upsert ──► product_prices + price_history
```
The frontend is exported as static files (`next build`) and served by FastAPI, so there is one service to deploy
and no CORS setup. In development `npm run dev` proxies `/api` to FastAPI.

Layering: `routers` (HTTP, auth, validation) → `services` (business rules, transactions) → `models`. Routers never contain checkout/commission maths.

## Tables
```
Marketplace
 users(id, email*, name, password_hash, role[customer|vendor|admin])
 vendors(id, user_id*→users, shop_name*, status[pending|approved|rejected], commission_rate)
 categories(id, name*, slug*)
 products(id, vendor_id→vendors, category_id→categories, name, description, image_url, price, is_active)
 inventory(product_id PK→products, quantity)                 -- 1:1, separate so it can be row-locked
 orders(id, customer_id→users, status, total, shipping_address)
 vendor_orders(id, order_id→orders, vendor_id→vendors, status, subtotal)   -- vendor-wise split
 order_items(id, vendor_order_id→vendor_orders, product_id→products?, product_name, unit_price, quantity)  -- price/name snapshot
 payments(id, order_id*→orders, amount, method, status, provider_ref)
 commissions(id, vendor_order_id*→vendor_orders, vendor_id, rate, amount, vendor_payout, settled_at)

Price comparison
 platforms(id, name*, slug*, color, delivery_fee)
 catalog_items(id, match_key*, name, brand, size_value, size_unit, category, image_url)   -- canonical product
 product_prices(id, catalog_item_id→, platform_id→, platform_title, price, mrp, in_stock, delivery_minutes, source_url, last_updated)  UNIQUE(item, platform)
 price_history(id, catalog_item_id, platform_id, price, in_stock, recorded_at)  -- append on change only
 ingest_runs(id, source, started_at, finished_at, records, errors, message)     -- pipeline audit

Real observations (Open Prices)
 observed_prices(id, product_code, title, brand, quantity, platform, store, city, price, mrp, observed_on, source_url)
```
`*` = unique. Money = `NUMERIC(12,2)` / `Decimal`, never float.

## Key design decisions (be ready to explain)
1. **Order splitting.** Customer pays once (`orders`), fulfilment is per vendor (`vendor_orders`). A vendor can only
   read/update its own `vendor_orders`, so ownership checks are one `vendor_id ==` comparison. Parent status is *derived*
   from children (`derive_order_status`).
2. **Snapshots.** `order_items` copy name + unit price; `commissions.rate` copies the vendor's rate at purchase time. Editing a
   product or changing the commission later never rewrites history.
3. **Commission.** `fee = round_half_up(subtotal × rate)`, `vendor_payout = subtotal − fee`, computed per vendor order at checkout.
4. **Settlement.** `POST /api/admin/settlements/run` stamps `settled_at` on commissions of *delivered*, unsettled vendor orders and returns per-vendor totals. Idempotent (second run returns nothing). Cancelled orders earn nothing. A real payout would call Razorpay Route / Stripe Connect here.
5. **Checkout is one transaction.** Stock check + decrement + order + split + payment + commission commit together; any failure rolls back. `SELECT … FOR UPDATE` prevents overselling under concurrency on Postgres.
6. **Status machine.** `pending→confirmed→shipped→delivered`, `cancel` only before shipping; cancelling restores stock.
7. **Auth/RBAC.** scrypt password hashes, JWT (HS256) with role claim, `require_role()` dependency; role is re-read from DB each request. Vendors must be `approved` to touch products (`approved_vendor` dependency). Other users' orders return 404, not 403, to avoid leaking existence.
8. **Validation/errors.** Pydantic bounds on every input (price > 0, qty 1..100, email, URL scheme); uniform `422 {detail, errors:[{field,message}]}`; 409 for conflicts; DB errors → generic 500 (logged, not leaked).

9. **Smart shopping list.** `parse` (rules, or an LLM if configured) → `match` against the catalogue → `optimise`.
   With 4 platforms there are only 15 combinations, so it tries all of them: buy each item at the cheapest platform
   in the combination, add each used platform's delivery fee, keep the lowest total. Exact, not heuristic. LLM output
   is clamped and validated, and never supplies a price.

10. **Chatbot.** Retrieval before generation: the demo catalogue, marketplace products and the matching recorded
    prices (filtered by city) go into the system prompt, and the model is told to answer only from them. It has no
    tools, so a prompt injection can change wording but not data. Clients cannot send `system` messages, lengths are
    capped, and model calls are limited to 20 a minute.
11. **Dashboard.** One endpoint returns everything, grouped by Indian calendar day, with each figure compared to
    the period before it. Aggregation is in Python to behave the same on SQLite and PostgreSQL.

12. **Real-data catalogue.** With `PRICE_SOURCES=open_prices` the catalogue is rebuilt from `observed_prices`
    after every sync (`services/publish.py`): barcode is the match key, item ids stay stable, delivery fees are zero
    because none are known.

## API (full list at /docs)
```
POST /api/auth/register | /register-vendor | /login      GET /api/auth/me
GET  /api/platforms  /compare/search  /compare/categories  /compare/items/{id}/history
GET  /api/categories  /products  /products/{id}            POST /api/orders   GET /api/orders[/{id}]
GET|POST /api/vendor/products   PUT|DELETE /api/vendor/products/{id}   GET /api/vendor/orders   PATCH /api/vendor/orders/{id}/status   GET /api/vendor/earnings
GET /api/admin/vendors  PATCH /api/admin/vendors/{id}   CRUD /api/admin/categories   GET /api/admin/products|orders
PATCH /api/admin/products/{id}/active   DELETE /api/admin/products/{id}   POST /api/admin/settlements/run   POST /api/admin/refresh-prices   GET /api/admin/ingest-runs
POST /api/assistant/shopping-list   POST /api/assistant/plan
GET /api/observed  /api/locations   POST /api/admin/refresh-real-prices
POST /api/assistant/chat            GET /api/admin/dashboard | /customers | /payments
```

## Known gaps / what I'd do next
Alembic migrations · refresh tokens + password reset · real payment gateway + webhooks · server-side cart ·
image upload (S3/Supabase Storage) · React Native app on this same API · pg_trgm search ·
rate limiting on auth routes · pagination on vendor/admin lists · automated tests + CI.
