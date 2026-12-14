"""Central configuration. Every secret / tunable comes from environment variables (.env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _db_url(url: str) -> str:
    """Hosted Postgres (Render, Supabase, Heroku) hands out postgres:// URLs; point them at the psycopg 3 driver."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def _bool(name: str, default: str = "0") -> bool:
    return os.getenv(name, default).lower() in {"1", "true", "yes"}


class Settings:
    DATABASE_URL: str = _db_url(os.getenv("DATABASE_URL") or f"sqlite:///{ROOT / 'bpower.db'}")
    JWT_SECRET: str = os.getenv("JWT_SECRET", "dev-only-change-me-use-a-long-random-string")
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    DEFAULT_COMMISSION_RATE: float = float(os.getenv("DEFAULT_COMMISSION_RATE", "0.10"))
    # Price-refresh scheduler. 0 disables the background loop.
    REFRESH_INTERVAL_MINUTES: int = int(os.getenv("REFRESH_INTERVAL_MINUTES", "15"))
    # Which price sources to run: "open_prices" (real, crowdsourced), "feed" (partner APIs), "mock" (made-up, for tests)
    PRICE_SOURCES: list[str] = [s.strip() for s in os.getenv("PRICE_SOURCES", "open_prices").split(",") if s.strip()]
    # real data only: the comparison catalogue is built from the recorded prices
    REAL_CATALOGUE: bool = PRICE_SOURCES == ["open_prices"]
    # Permitted partner / licensed feeds (JSON APIs) for the "feed" source: "blinkit=https://...,zepto=https://..."
    PRICE_FEEDS: dict[str, str] = dict(p.strip().split("=", 1) for p in os.getenv("PRICE_FEEDS", "").split(",") if "=" in p)
    PRICE_FEED_API_KEY: str = os.getenv("PRICE_FEED_API_KEY", "")
    # private password for the seeded admin account; empty means the public demo password
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "")
    # data.gov.in key for the daily mandi prices; the default is the portal's public sample key
    DATA_GOV_API_KEY: str = os.getenv("DATA_GOV_API_KEY") or "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"
    SEED_DEMO_DATA: bool = _bool("SEED_DEMO_DATA", "1")
    # sample customers and a month of orders, so the admin dashboard has something to show
    SEED_DEMO_ORDERS: bool = _bool("SEED_DEMO_ORDERS", "0")
    IMG_DIR: Path = ROOT / "frontend" / "public" / "static" / "img"
    WEB_DIR: Path = ROOT / "frontend" / "out"          # Next.js static export (npm run build)
    # Optional AI parser for the shopping-list assistant: any OpenAI-compatible chat-completions endpoint.
    LLM_API_URL: str = os.getenv("LLM_API_URL", "")
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "")
    ENABLE_DEMO_STORE: bool = _bool("ENABLE_DEMO_STORE", "1")


settings = Settings()
