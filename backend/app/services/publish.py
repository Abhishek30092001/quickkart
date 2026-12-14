"""Real-data mode: build the comparison catalogue from recorded prices.

One catalogue item per barcode (so matching is exact) and one offer per platform: the latest observation.
Demo rows are removed. Nothing is invented: there is no delivery time or fee in the data, so none is shown,
and price history is the list of earlier observations.
"""
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import CatalogItem, ObservedPrice, Platform, PriceHistory, ProductPrice

KEY = "ean:"
SHOPS = ("Shops", "store", "#64748b")          # every physical shop, shown with its name and city
MANDI = ("Mandi (wholesale)", "mandi", "#16a34a")   # government wholesale market prices, kept apart from retail


def _when(r: ObservedPrice) -> datetime:
    return datetime.combine(r.observed_on, datetime.min.time().replace(hour=12), timezone.utc)


def _remove(db: Session, items: list[CatalogItem]) -> None:
    if items:
        db.execute(delete(PriceHistory).where(PriceHistory.catalog_item_id.in_([i.id for i in items])))
        for item in items:
            db.delete(item)                                    # cascades to its offers
        db.flush()


def unpublish(db: Session) -> None:
    """Back to demo or feed data: take the recorded-price items out so the two never mix."""
    _remove(db, list(db.scalars(select(CatalogItem).where(CatalogItem.match_key.startswith(KEY)))))
    db.commit()


def publish(db: Session) -> int:
    """Idempotent. Returns the number of catalogue items. Item ids stay stable between runs."""
    rows = list(db.scalars(select(ObservedPrice).order_by(ObservedPrice.observed_on.desc(), ObservedPrice.id.desc())))
    by_code: dict[str, list[ObservedPrice]] = {}
    for r in rows:
        by_code.setdefault(r.product_code, []).append(r)

    platforms = {p.slug: p for p in db.scalars(select(Platform))}
    for name, slug, color in (SHOPS, MANDI):
        if slug not in platforms:
            platforms[slug] = Platform(name=name, slug=slug, color=color)
            db.add(platforms[slug])
    for p in platforms.values():
        p.delivery_fee = Decimal(0)                            # demo fees would be made-up numbers
    db.flush()

    items = {i.match_key: i for i in db.scalars(select(CatalogItem))}
    stale = [i for key, i in items.items() if not key.startswith(KEY) or (rows and key[len(KEY):] not in by_code)]
    _remove(db, stale)

    for code, seen in by_code.items():                         # seen is newest first
        head = seen[0]
        item = items.get(KEY + code)
        if item is None:
            item = CatalogItem(match_key=KEY + code, name=head.title[:200])
            db.add(item)
        size = head.quantity if head.quantity.lower().replace(" ", "") not in head.title.lower().replace(" ", "") else ""
        item.name = f"{head.title} {size}".strip()[:200]
        item.brand, item.category = head.brand[:100], head.category
        item.image_url = next((r.image_url for r in seen if r.image_url), "")

        latest: dict[str, ObservedPrice] = {}
        for r in seen:
            latest.setdefault(r.platform, r)
        offers = {o.platform_id: o for o in item.prices}
        for slug, r in latest.items():
            platform = platforms.get(slug)
            if platform is None:
                continue
            offer = offers.pop(platform.id, None)
            if offer is None:
                offer = ProductPrice(platform_id=platform.id)
                item.prices.append(offer)
            offer.platform_title = ", ".join(x for x in (r.store, r.city) if x)[:250]
            offer.price, offer.mrp, offer.in_stock = r.price, r.mrp, True
            offer.delivery_minutes, offer.source_url, offer.last_updated = None, r.source_url, _when(r)
        for gone in offers.values():
            item.prices.remove(gone)
    db.flush()

    ids = dict(db.execute(select(CatalogItem.match_key, CatalogItem.id)).all())
    db.execute(delete(PriceHistory))
    db.add_all(PriceHistory(catalog_item_id=ids[KEY + r.product_code], platform_id=platforms[r.platform].id,
                            price=r.price, in_stock=True, recorded_at=_when(r))
               for r in rows if r.platform in platforms)
    db.commit()
    return len(by_code)
