"""Takes RawOffers from any price source, matches them to catalog items, upserts latest price,
and appends history only when something changed."""
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import CatalogItem, IngestRun, Platform, PriceHistory, ProductPrice
from .matching import best_candidate, display_name, signature

log = logging.getLogger("ingest")


@dataclass
class RawOffer:
    platform: str                    # slug, e.g. "blinkit"
    title: str
    price: Decimal
    mrp: Decimal | None = None
    in_stock: bool = True
    delivery_minutes: int | None = None
    image_url: str = ""
    url: str = ""
    brand: str = ""
    category: str = ""
    extra: dict = field(default_factory=dict)


def _platform(db: Session, slug: str) -> Platform:
    p = db.scalar(select(Platform).where(Platform.slug == slug))
    if p is None:
        p = Platform(name=slug.replace("-", " ").title(), slug=slug)
        db.add(p)
        db.flush()
    return p


def _find_or_create_item(db: Session, offer: RawOffer) -> CatalogItem:
    sig = signature(offer.title, offer.brand)
    item = db.scalar(select(CatalogItem).where(CatalogItem.match_key == sig.key))
    if item:
        return item
    # fuzzy: same brand + same size
    q = select(CatalogItem).where(CatalogItem.brand == sig.brand)
    q = q.where(CatalogItem.size_value == sig.size_value) if sig.size_value is not None else q.where(CatalogItem.size_value.is_(None))
    cands = []
    for c in db.scalars(q):
        cands.append((c.id, signature(c.name, c.brand)))
    hit = best_candidate(sig, cands)
    if hit:
        return db.get(CatalogItem, hit[0])
    item = CatalogItem(match_key=sig.key, name=display_name(offer.title), brand=sig.brand, size_value=sig.size_value,
                       size_unit=sig.size_unit, category=offer.category, image_url=offer.image_url)
    db.add(item)
    db.flush()
    return item


def upsert_offer(db: Session, offer: RawOffer, now: datetime | None = None) -> bool:
    """Returns True if price/stock changed (or row is new)."""
    now = now or datetime.now(timezone.utc)
    platform = _platform(db, offer.platform)
    item = _find_or_create_item(db, offer)
    if offer.image_url and not item.image_url:
        item.image_url = offer.image_url
    row = db.scalar(select(ProductPrice).where(ProductPrice.catalog_item_id == item.id,
                                               ProductPrice.platform_id == platform.id))
    if row is None:
        row = ProductPrice(catalog_item_id=item.id, platform_id=platform.id)
        db.add(row)
        changed = True
    else:
        changed = row.price != offer.price or row.in_stock != offer.in_stock
    row.platform_title = offer.title
    row.price, row.mrp, row.in_stock = offer.price, offer.mrp, offer.in_stock
    row.delivery_minutes, row.source_url, row.last_updated = offer.delivery_minutes, offer.url, now
    if changed:
        db.add(PriceHistory(catalog_item_id=item.id, platform_id=platform.id, price=offer.price,
                            in_stock=offer.in_stock, recorded_at=now))
    return changed


def run_source(db: Session, source) -> IngestRun:
    """Run one PriceSource. A bad record never aborts the run; errors are counted + logged."""
    run = IngestRun(source=source.name)
    db.add(run)
    db.flush()
    try:
        for offer in source.fetch():
            try:
                with db.begin_nested():
                    upsert_offer(db, offer)
                run.records += 1
            except Exception as e:  # noqa: BLE001 – isolate bad rows
                run.errors += 1
                log.warning("bad offer %r: %s", offer.title, e)
    except Exception as e:  # noqa: BLE001 – source-level failure (network, auth ...)
        run.errors += 1
        run.message = f"source failed: {e}"
        log.exception("source %s failed", source.name)
    run.finished_at = datetime.now(timezone.utc)
    db.commit()
    return run
