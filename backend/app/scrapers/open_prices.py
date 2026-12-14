"""Real prices from Open Prices (https://prices.openfoodfacts.org): a crowdsourced, openly licensed (ODbL)
database with a public API. People photograph price tags and receipts, including ones from Blinkit, Zepto and
Instamart. This is a permitted source; the quick-commerce sites themselves are never contacted.

These are dated observations, not a live feed.
"""
from datetime import date
from decimal import Decimal, InvalidOperation

from .http_json import HttpJsonSource

API = "https://prices.openfoodfacts.org/api/v1/prices"
SITE = "https://prices.openfoodfacts.org/products/"
APPS = {"blinkit": "blinkit", "grofers": "blinkit", "zepto": "zepto", "instamart": "instamart",
        "swiggy": "instamart", "bigbasket": "bigbasket"}


def parse_observation(rec: dict) -> dict | None:
    """One API record -> columns of ObservedPrice, or None if it is not a usable product price."""
    product, loc = rec.get("product") or {}, rec.get("location") or {}
    code, title = rec.get("product_code"), (product.get("product_name") or "").strip()
    if not code or not title or rec.get("duplicate_of") or rec.get("currency") != "INR":
        return None
    price = Decimal(str(rec["price"]))
    if price <= 0:
        return None
    full = rec.get("price_without_discount")
    seller = loc.get("osm_name") or (loc.get("website_url") or "").split("//")[-1].strip("/")
    platform = next((slug for key, slug in APPS.items() if key in seller.lower()), "store")
    quantity = product.get("quantity") or " ".join(
        str(x) for x in (product.get("product_quantity"), product.get("product_quantity_unit")) if x)
    image = product.get("image_url") or ""
    return {"id": int(rec["id"]), "product_code": str(code)[:64], "title": title[:255],
            "brand": (product.get("brands") or "").split(",")[0].strip()[:120], "quantity": str(quantity)[:40],
            "image_url": image[:500] if image.startswith("https://") else "", "platform": platform,
            "store": seller[:200], "city": (loc.get("osm_address_city") or "")[:120], "price": price,
            "mrp": Decimal(str(full)) if full and Decimal(str(full)) > price else None,
            "observed_on": date.fromisoformat(rec["date"]), "source_url": (SITE + str(code))[:300]}


class OpenPricesSource(HttpJsonSource):
    """Same retry / rate-limit client as other JSON sources; this API pages with page + size."""

    def __init__(self, currency: str = "INR", **kw):
        super().__init__(API, "open_prices", name="open_prices", **kw)
        self.currency = currency

    def fetch(self) -> list[dict]:
        out, page, pages = [], 1, 1
        while page <= min(pages, self.max_pages):
            data = self._get({"currency": self.currency, "page": page, "size": 100, "order_by": "id"})
            pages = data["pages"]
            for rec in data["items"]:
                try:
                    if row := parse_observation(rec):
                        out.append(row)
                except (KeyError, InvalidOperation, TypeError, ValueError):
                    continue                                   # one bad record never stops the run
            page += 1
        return out
