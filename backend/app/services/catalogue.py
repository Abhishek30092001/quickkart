"""The comparison catalogue as the pages see it: each product with its offers, optionally for one city."""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..models import CatalogItem, ObservedPrice, Platform, ProductPrice
from .matching import parse_quantity
from .publish import KEY, _when


def _size(item: CatalogItem) -> tuple[float | None, str]:
    if item.size_value:
        return float(item.size_value), item.size_unit
    value, unit, _ = parse_quantity(item.name)
    return (float(value), unit) if value else (None, "")


def size_label(value: float | None, unit: str) -> str:
    if not value:
        return ""
    if unit in ("g", "ml") and value >= 1000:
        return f"{value / 1000:g} {'kg' if unit == 'g' else 'l'}"
    return f"{value:g} {unit}"


def unit_price(price: float, value: float | None, unit: str) -> tuple[float | None, str]:
    """Price per 100 g / 100 ml, or per piece for multi-packs, so different pack sizes can be compared."""
    if value and unit in ("g", "ml"):
        return round(price * 100 / value, 2), f"100 {unit}"
    if value and unit == "pc" and value > 1:
        return round(price / value, 2), "piece"
    return None, ""


def offer(platform: Platform, size: tuple, *, id, title, price, mrp, in_stock, minutes, url, updated) -> dict:
    discount = round(float((mrp - price) / mrp * 100)) if mrp and mrp > price else 0
    fee = platform.delivery_fee or Decimal(0)
    per, per_label = unit_price(float(price), *size)
    return {"id": id, "platform": platform.name, "platform_slug": platform.slug, "color": platform.color,
            "title": title, "price": float(price), "mrp": float(mrp) if mrp else None, "discount_pct": discount,
            "in_stock": in_stock, "delivery_minutes": minutes, "delivery_fee": float(fee),
            "landed_price": float(price + fee), "url": url, "last_updated": updated.isoformat(),
            "unit_price": per, "unit": per_label, "is_lowest": False}


def summarise(base: dict, offers: list[dict]) -> dict:
    """Order the offers, mark the lowest one and fill in the fields derived from them."""
    offers = sorted((dict(o) for o in offers), key=lambda o: (not o["in_stock"], o["price"], o["delivery_minutes"] or 999))
    in_stock = [o for o in offers if o["in_stock"]]
    lowest = in_stock[0] if in_stock else None
    for o in offers:
        o["is_lowest"] = o is lowest
    timed = [o for o in in_stock if o["delivery_minutes"]]
    return {**base, "offers": offers,
            "lowest_price": lowest["price"] if lowest else None,
            "best_platform": lowest["platform"] if lowest else None,
            "fastest_platform": min(timed, key=lambda o: o["delivery_minutes"])["platform"] if timed else None,
            "max_saving": round(max(o["price"] for o in in_stock) - lowest["price"], 2) if lowest else 0,
            "discount_pct": max((o["discount_pct"] for o in offers), default=0),
            "last_updated": max((o["last_updated"] for o in offers), default=None)}


def present(item: CatalogItem) -> dict:
    size = _size(item)
    base = {"id": item.id, "name": item.name, "brand": item.brand, "category": item.category,
            "image_url": item.image_url, "size": size_label(*size),
            "code": item.match_key[len(KEY):] if item.match_key.startswith(KEY) else None}
    return summarise(base, [offer(p.platform, size, id=p.id, title=p.platform_title, price=p.price, mrp=p.mrp,
                                  in_stock=p.in_stock, minutes=p.delivery_minutes, url=p.source_url,
                                  updated=p.last_updated) for p in item.prices])


def load(db: Session, city: str = "") -> list[dict]:
    """Every product. With a city (recorded prices only) just what was seen there, at the price seen there."""
    stmt = select(CatalogItem).options(selectinload(CatalogItem.prices).selectinload(ProductPrice.platform))
    items = [present(i) for i in db.scalars(stmt)]
    if not city or not settings.REAL_CATALOGUE:
        return items

    platforms = {p.slug: p for p in db.scalars(select(Platform))}
    latest: dict[str, dict[str, ObservedPrice]] = {}            # barcode -> platform -> newest record in the city
    for r in db.scalars(select(ObservedPrice).where(ObservedPrice.city == city)
                        .order_by(ObservedPrice.observed_on.desc(), ObservedPrice.id.desc())):
        latest.setdefault(r.product_code, {}).setdefault(r.platform, r)
    out = []
    for item in items:
        rows = latest.get(item["code"] or "")
        if not rows:
            continue
        size = parse_quantity(item["name"])[:2]
        out.append(summarise(item, [
            offer(platforms[slug], (float(size[0]), size[1]) if size[0] else (None, ""), id=r.id,
                  title=", ".join(x for x in (r.store, r.city) if x), price=r.price, mrp=r.mrp, in_stock=True,
                  minutes=None, url=r.source_url, updated=_when(r))
            for slug, r in rows.items() if slug in platforms]))
    return out
