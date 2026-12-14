"""Central configuration. Every secret / tunable comes from environment variables (.env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _bool(name: str, default: str = "0") -> bool:
    return os.getenv(name, default).lower() in {"1", "true", "yes"}


class Settings:
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'bpower.db'}")
    JWT_SECRET: str = os.getenv("JWT_SECRET", "dev-only-change-me-use-a-long-random-string")
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    DEFAULT_COMMISSION_RATE: float = float(os.getenv("DEFAULT_COMMISSION_RATE", "0.10"))
    # Price-refresh scheduler. 0 disables the background loop.
    REFRESH_INTERVAL_MINUTES: int = int(os.getenv("REFRESH_INTERVAL_MINUTES", "15"))
    # Which price sources to run: comma list of "mock", "feed"
    PRICE_SOURCES: list[str] = [s.strip() for s in os.getenv("PRICE_SOURCES", "mock").split(",") if s.strip()]
    # Permitted partner / licensed feed (JSON API). Used by the "feed" source.
    PRICE_FEED_URL: str = os.getenv("PRICE_FEED_URL", "")
    PRICE_FEED_API_KEY: str = os.getenv("PRICE_FEED_API_KEY", "")
    SEED_DEMO_DATA: bool = _bool("SEED_DEMO_DATA", "1")
    FRONTEND_DIR: Path = ROOT / "frontend"


settings = Settings()
