"""Mock price source built from catalog_data.py.

Used for development, tests and demos. Prices are derived deterministically from each product's MRP
(so every run looks the same); `jitter=True` simulates minute-by-minute movement so the scheduler,
last-updated timestamps and price history are visibly working.
"""
import hashlib
import random
import re
from decimal import Decimal
from pathlib import Path

from ..config import settings
from ..services.ingest import RawOffer
from .catalog_data import ALIASES, CATALOG, SAMPLE_PRICES

PLATFORM_ETA = {"blinkit": 10, "zepto": 9, "instamart": 14, "bigbasket": 20}


def img(title: str) -> str:
    """Real packshot (downloaded by tools/fetch_product_images.py) if present, else the generated illustration."""
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    for ext in ("jpg", "png", "webp"):
        if (settings.FRONTEND_DIR / "img" / f"{slug}.{ext}").exists():
            return f"/static/img/{slug}.{ext}"
    return f"/static/img/{slug}.svg"


def _h(*parts) -> float:
    """Stable pseudo-random number in [0,1) from the given strings."""
    return int(hashlib.md5("|".join(parts).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def derive(title: str, mrp: int, platform: str):
    """-> (price, in_stock, listed_on_platform)"""
    if title in SAMPLE_PRICES:
        price, stock = SAMPLE_PRICES[title][platform]
        return price, bool(stock), True
    if _h(title, platform, "listed") < (0.15 if platform in ("instamart", "bigbasket") else 0.03):
        return 0, False, False                                    # not sold there
    price = max(1, round(mrp * (0.90 + 0.10 * _h(title, platform, "price"))))
    if mrp <= 20:
        price = mrp - (1 if _h(title, platform, "d") < .3 else 0)
    return price, _h(title, platform, "stock") > 0.07, True


class MockSource:
    name = "mock"

    def __init__(self, jitter: bool = False, seed: int | None = None):
        self.jitter = jitter
        self.rng = random.Random(seed)

    def fetch(self):
        for title, category, mrp, _ in CATALOG:
            for platform, base_eta in PLATFORM_ETA.items():
                price, in_stock, listed = derive(title, mrp, platform)
                if not listed:
                    continue
                p = Decimal(price)
                if self.jitter:
                    p = max(Decimal(1), p + Decimal(self.rng.choice([-2, -1, 0, 0, 0, 1, 2])))
                    if self.rng.random() < 0.03:
                        in_stock = not in_stock
                yield RawOffer(
                    platform=platform, title=ALIASES.get((platform, title), title), price=p, mrp=Decimal(mrp),
                    in_stock=in_stock, delivery_minutes=base_eta + (self.rng.randint(-1, 3) if self.jitter else int(_h(title, platform, "eta") * 3)),
                    image_url=img(title), category=category,
                    url=f"https://example.com/{platform}/{re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')}")
