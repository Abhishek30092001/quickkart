"""Real city prices from the Government of India's open data: data.gov.in, "daily prices of commodities from
various markets (mandi)", Ministry of Agriculture, licensed for reuse under GODL-India.

These are WHOLESALE prices at agricultural markets, quoted per quintal. They are shown per kg, labelled as
wholesale everywhere and never merged with shop or app products. The source publishes only the current day, so
each download is kept and the price history builds up over time.
"""
import hashlib
import logging
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import IngestRun, ObservedPrice, utcnow
from ..scrapers.http_json import HttpJsonSource

log = logging.getLogger("mandi")


def _hide_key(record: logging.LogRecord) -> bool:
    """httpx logs full addresses; this API takes its key in the address."""
    record.args = tuple(re.sub(r"api-key=[^&]+", "api-key=***", str(a)) if "api-key=" in str(a) else a for a in record.args or ())
    return True


logging.getLogger("httpx").addFilter(_hide_key)
SOURCE = PLATFORM = "mandi"
API = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
SITE = "https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi"
MAX_AGE = timedelta(hours=12)
KEEP = timedelta(days=365)
PAGE = 10                                   # the public sample key returns at most ten records a request
CITIES = {"Kanpur": ("Uttar Pradesh", 26.4499, 80.3319)}     # district -> state, position (for "near me")

VEG, GRAIN, PANTRY = "Fruits & Vegetables", "Atta, Rice & Dal", "Masala, Oil & More"
# start of the commodity name -> (our id, label, category). Anything else (wood, cotton, fodder ...) is skipped.
FOODS = {
    "potato": ("potato", "Potato", VEG), "onion": ("onion", "Onion", VEG), "tomato": ("tomato", "Tomato", VEG),
    "garlic": ("garlic", "Garlic", VEG), "ginger": ("ginger", "Ginger", VEG), "green chilli": ("chilli", "Green chilli", VEG),
    "carrot": ("carrot", "Carrot", VEG), "cauliflower": ("cauliflower", "Cauliflower", VEG), "cabbage": ("cabbage", "Cabbage", VEG),
    "brinjal": ("brinjal", "Brinjal", VEG), "bhindi": ("bhindi", "Bhindi (okra)", VEG), "pumpkin": ("pumpkin", "Pumpkin", VEG),
    "cucumbar": ("cucumber", "Cucumber", VEG), "cucumber": ("cucumber", "Cucumber", VEG), "bottle gourd": ("lauki", "Bottle gourd", VEG),
    "capsicum": ("capsicum", "Capsicum", VEG), "spinach": ("spinach", "Spinach", VEG), "lemon": ("lemon", "Lemon", VEG),
    "banana": ("banana", "Banana", VEG), "apple": ("apple", "Apple", VEG), "mango": ("mango", "Mango", VEG),
    "guava": ("guava", "Guava", VEG), "papaya": ("papaya", "Papaya", VEG),
    "wheat": ("wheat", "Wheat", GRAIN), "paddy": ("paddy", "Paddy", GRAIN), "rice": ("rice", "Rice", GRAIN),
    "bajra": ("bajra", "Bajra", GRAIN), "maize": ("maize", "Maize", GRAIN), "jowar": ("jowar", "Jowar", GRAIN),
    "barley": ("barley", "Barley", GRAIN), "arhar": ("arhar", "Arhar whole", GRAIN), "bengal gram": ("chana", "Chana whole", GRAIN),
    "lentil": ("masur", "Masur whole", GRAIN), "black gram": ("urad", "Urad whole", GRAIN), "green gram": ("moong", "Moong whole", GRAIN),
    "peas": ("peas", "Peas", GRAIN), "mustard": ("mustard", "Mustard seed", PANTRY), "gur": ("jaggery", "Jaggery", PANTRY),
}


def parse(records: list[dict]) -> list[dict]:
    """API records -> ObservedPrice rows: per city, food and day, the lowest of the markets' usual (modal) prices."""
    best: dict[tuple, dict] = {}
    for rec in records:
        try:
            city = str(rec["district"]).strip()
            if city not in CITIES:                      # the API matches text: "Kanpur" also finds "Kanpur Dehat"
                continue
            name = str(rec["commodity"]).strip().lower()
            food = next((v for k, v in FOODS.items() if name.startswith(k)), None)
            price = (Decimal(str(rec["modal_price"])) / 100).quantize(Decimal("0.01"))
            day = datetime.strptime(rec["arrival_date"], "%d/%m/%Y").date()
        except (KeyError, InvalidOperation, ValueError, TypeError):
            continue
        if not food or price <= 0:
            continue
        slug, label, category = food
        key = (city, slug, day)
        if key in best and best[key]["price"] <= price:
            continue
        _, lat, lon = CITIES[city]
        row_id = -int(hashlib.sha256(f"{city}|{slug}|{day}".encode()).hexdigest()[:7], 16) - 1   # below the other source's ids
        best[key] = {"id": row_id, "product_code": f"mandi-{slug}", "title": f"{label} (wholesale)", "brand": "",
                     "category": category, "quantity": "1 kg", "image_url": f"/static/img/mandi/{slug}.svg",
                     "platform": PLATFORM, "store": str(rec.get("market", ""))[:200], "city": city, "lat": lat, "lon": lon,
                     "price": price, "mrp": None, "observed_on": day, "source_url": SITE}
    return list(best.values())


class MandiSource(HttpJsonSource):
    """Same retry / rate-limit client as the other JSON sources; this API pages with offset + limit."""

    def __init__(self, **kw):
        super().__init__(API, SOURCE, name=SOURCE, **kw)

    def fetch(self) -> list[dict]:
        records = []
        for city, (state, _, _) in CITIES.items():
            for page in range(20):
                data = self._get({"api-key": settings.DATA_GOV_API_KEY, "format": "json", "limit": PAGE, "offset": page * PAGE,
                                  "filters[state.keyword]": state, "filters[district]": city})
                records += data["records"]
                if len(data["records"]) < PAGE:
                    break
        return parse(records)


def sync(db: Session, force: bool = False, source=None) -> IngestRun | None:
    """Add today's prices. Returns None if the last good run is still fresh. A failure keeps what we have."""
    if not force and db.scalar(select(IngestRun.id).where(
            IngestRun.source == SOURCE, IngestRun.errors == 0, IngestRun.finished_at > utcnow() - MAX_AGE).limit(1)):
        return None
    run = IngestRun(source=SOURCE, records=0, errors=0, message="")
    try:
        rows = (source or MandiSource()).fetch()
        for row in rows:
            db.merge(ObservedPrice(**row))
        db.execute(delete(ObservedPrice).where(ObservedPrice.platform == PLATFORM, ObservedPrice.observed_on < date.today() - KEEP))
        db.flush()
        run.records = len(rows)
    except Exception as e:  # noqa: BLE001 - network or format problem: record it, keep what we have
        db.rollback()
        run.errors, run.message = 1, f"source failed: {type(e).__name__}"     # not str(e): the URL carries the key
        log.warning("mandi sync failed: %s", type(e).__name__)
    run.finished_at = utcnow()
    db.add(run)
    db.commit()
    return run
