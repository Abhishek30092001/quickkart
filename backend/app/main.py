import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from . import scheduler
from .config import settings
from .db import Base, SessionLocal, engine
from .routers import admin, assistant, auth, chat, compare, demo_store, observed, shop, vendor
from .seed import seed, seed_demo_orders
from .services import observed as observed_svc
from .services.publish import publish

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)     # production: replace with Alembic migrations
    observed_svc.ensure_schema(engine)
    if settings.SEED_DEMO_DATA:
        with SessionLocal() as db:
            seed(db)
            if settings.SEED_DEMO_ORDERS:
                seed_demo_orders(db)
    if settings.REAL_CATALOGUE:
        with SessionLocal() as db:
            publish(db)
    task = asyncio.create_task(scheduler.loop()) if settings.REFRESH_INTERVAL_MINUTES > 0 else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="B-POWER Quick-Commerce Comparison & Marketplace", version="1.0.0", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    errs = [{"field": ".".join(str(x) for x in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse({"detail": "Validation failed", "errors": errs}, status_code=422)


@app.exception_handler(SQLAlchemyError)
async def db_handler(_: Request, exc: SQLAlchemyError):
    logging.getLogger("db").exception("database error")
    return JSONResponse({"detail": "Database error"}, status_code=500)


for r in (auth.router, compare.router, assistant.router, chat.router, observed.router, shop.router, vendor.router, admin.router):
    app.include_router(r)
if settings.ENABLE_DEMO_STORE:
    app.include_router(demo_store.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/{rest:path}", include_in_schema=False)
def api_404(rest: str):
    raise HTTPException(404, "Unknown API route")


# Product images are served directly; the UI is the Next.js static export (cd frontend && npm run build).
app.mount("/static/img", StaticFiles(directory=settings.IMG_DIR), name="images")
if (settings.WEB_DIR / "index.html").exists():
    app.mount("/", StaticFiles(directory=settings.WEB_DIR, html=True), name="web")
else:
    @app.get("/", include_in_schema=False)
    def not_built():
        return HTMLResponse("<p>API is running (<a href='/docs'>/docs</a>). Build the UI: "
                            "<code>cd frontend &amp;&amp; npm install &amp;&amp; npm run build</code>, then restart.</p>")
