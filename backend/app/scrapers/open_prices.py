"""Real prices from Open Prices (https://prices.openfoodfacts.org): a crowdsourced, openly licensed (ODbL)
database with a public API. People photograph price tags and receipts, including ones from Blinkit, Zepto and
Instamart. This is a permitted source; the quick-commerce sites themselves are never contacted.

These are dated observations, not a live feed.
"""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from .http_json import HttpJsonSource

API = "https://prices.openfoodfacts.org/api/v1/prices"
SITE = "https://prices.openfoodfacts.org/products/"
APPS = {"blinkit": "blinkit", "grofers": "blinkit", "zepto": "zepto", "instamart": "instamart",
        "swiggy": "instamart", "bigbasket": "bigbasket"}

# OpenStreetMap spells one city several ways
CITY_ALIASES = {"bangalore": "Bengaluru", "gurgaon": "Gurugram", "new delhi": "Delhi", "नई दिल्ली": "Delhi",
                "zone 12 alandur": "Chennai", "chennai corporation": "Chennai", "pune city": "Pune",
                "pimpri-chinchwad": "Pune", "wagholi": "Pune", "katraj": "Pune", "dhayari": "Pune",
                "mumbai city": "Mumbai", "mumbai suburban": "Mumbai",
                "guntur municipal corporation": "Guntur", "nagpur city": "Nagpur"}


def city_name(raw: str | None) -> str:
    raw = (raw or "").strip()
    return CITY_ALIASES.get(raw.lower(), raw)[:120]


# First match wins. Whole words only ("cola" must not match "chocolate"), looked for in the name and then the tags.
CATEGORY_WORDS = [                                   # "|" separated words or phrases
    ("Cleaning Essentials", "detergent|dishwash|cleaner|cleaning"),
    ("Personal Care", "body milk|active salt|nivea|colgate|soap|shampoo|toothpaste|hygiene|cosmetic|facewash|lotion|deodorant"),
    # phrases that the single words further down would misread
    ("Cold Drinks & Juices", "milkshake|milk shake|shake|buttermilk|lassi|thumps up|frooti|maaza|sprite|pepsi|coca"),
    ("Sweet Tooth", "dairy milk|chocolate|milkybar|kitkat"),
    ("Sauces & Spreads", "peanut butter|sauce|spread|jam|ketchup|pickle|honey|chutney"),
    ("Breakfast & Instant Food", "noodle|maggi|maggie|oats|muesli|cornflake|cereal|pasta|vermicelli|poha|upma"),
    ("Bakery & Biscuits", "biscuit|cookie|bread|cake|rusk|wafer|bakery"),
    ("Sweet Tooth", "candy|candies|toffee|dessert|confectionery|sweets"),
    ("Snacks & Munchies", "snack|chips|crisps|namkeen|nuts|peanut|cashew|almond|popcorn|nachos|bhujia|bakarwadi|puffs"),
    ("Tea, Coffee & Health Drinks", "tea|coffee|malted|protein"),
    ("Cold Drinks & Juices", "juice|soda|cola|drink|water|nectar|beverage"),
    ("Dairy, Bread & Eggs", "milk|cheese|butter|yogurt|curd|dahi|paneer|egg|dairy|dairies"),
    ("Atta, Rice & Dal", "flour|atta|rice|pulses|lentil|dal|grain"),
    ("Masala, Oil & More", "spice|masala|oil|salt|sugar|condiment|ghee"),
]
UMBRELLA = "plant-based-foods-and-beverages"          # the source puts this on almost every food


def category_of(title: str, tags: list | None) -> str:
    specific = " ".join(tag.split(":")[-1] for tag in tags or [] if UMBRELLA not in tag and "plant-based-foods" not in tag)
    for text in (title.lower(), specific.lower().replace("-", " ")):
        for name, words in CATEGORY_WORDS:
            if re.search(rf"\b({words})(s|es)?\b", text):
                return name
    return "More"


def parse_observation(rec: dict) -> dict | None:
    """One API record -> columns of ObservedPrice, or None if it is not a usable product price."""
    product, loc = rec.get("product") or {}, rec.get("location") or {}
    code, title = rec.get("product_code"), (product.get("product_name") or "").strip()
    if not code or not title or rec.get("duplicate_of") or rec.get("currency") != "INR":
        return None
    if (loc.get("osm_address_country") or "India") not in ("India", "भारत"):
        return None                                            # a rupee price recorded abroad is a data error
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
            "brand": (product.get("brands") or "").split(",")[0].strip()[:120],
            "category": category_of(title, product.get("categories_tags")), "quantity": str(quantity)[:40],
            "image_url": image[:500] if image.startswith("https://") else "", "platform": platform,
            "store": seller[:200], "city": city_name(loc.get("osm_address_city")),
            "lat": loc.get("osm_lat"), "lon": loc.get("osm_lon"), "price": price,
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
