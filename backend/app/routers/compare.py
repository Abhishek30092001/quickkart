"""Price comparison API (public)."""
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import CatalogItem, Platform, PriceHistory, ProductPrice

router = APIRouter(prefix="/api", tags=["compare"])


def _offer(p: ProductPrice, lowest_id: int | None) -> dict:
    mrp = p.mrp
    discount = round(float((mrp - p.price) / mrp * 100)) if mrp and mrp > p.price else 0
    fee = p.platform.delivery_fee or Decimal(0)
    return {"id": p.id, "platform": p.platform.name, "platform_slug": p.platform.slug, "color": p.platform.color,
            "title": p.platform_title, "price": float(p.price), "mrp": float(mrp) if mrp else None,
            "discount_pct": discount, "in_stock": p.in_stock, "delivery_minutes": p.delivery_minutes,
            "delivery_fee": float(fee), "landed_price": float(p.price + fee), "url": p.source_url,
            "last_updated": p.last_updated.isoformat(), "is_lowest": p.id == lowest_id}


def _present(item: CatalogItem, platforms: set[str] | None) -> dict:
    prices = [p for p in item.prices if not platforms or p.platform.slug in platforms]
    in_stock = [p for p in prices if p.in_stock]
    lowest = min(in_stock, key=lambda p: (p.price, p.delivery_minutes or 999), default=None)
    offers = sorted((_offer(p, lowest.id if lowest else None) for p in prices),
                    key=lambda o: (not o["in_stock"], o["price"], o["delivery_minutes"] or 999))
    fastest = min((p for p in in_stock if p.delivery_minutes), key=lambda p: p.delivery_minutes, default=None)
    highest = max((p.price for p in in_stock), default=None)
    return {"id": item.id, "name": item.name, "brand": item.brand, "category": item.category,
            "image_url": item.image_url, "offers": offers,
            "lowest_price": float(lowest.price) if lowest else None,
            "best_platform": lowest.platform.name if lowest else None,
            "fastest_platform": fastest.platform.name if fastest else None,
            "max_saving": float(highest - lowest.price) if lowest and highest else 0,
            "last_updated": max((p.last_updated for p in prices), default=None)}


@router.get("/platforms")
def platforms(db: Session = Depends(get_db)):
    listed = set(db.scalars(select(ProductPrice.platform_id).distinct()))      # hide platforms we have no price for
    return [{"id": p.id, "name": p.name, "slug": p.slug, "color": p.color}
            for p in db.scalars(select(Platform).order_by(Platform.name)) if p.id in listed]


@router.get("/compare/search")
def search(q: str = Query("", max_length=100),
           platform: list[str] = Query(default=[]),
           in_stock_only: bool = False,
           min_price: float | None = Query(None, ge=0),
           max_price: float | None = Query(None, ge=0),
           category: str | None = None,
           sort: Literal["relevance", "price_asc", "price_desc", "discount", "fastest"] = "relevance",
           limit: int = Query(24, ge=1, le=100), offset: int = Query(0, ge=0),
           db: Session = Depends(get_db)):
    stmt = select(CatalogItem).options(selectinload(CatalogItem.prices).selectinload(ProductPrice.platform))
    for term in q.lower().split():                      # every word must appear in name or brand
        like = f"%{term}%"
        stmt = stmt.where(CatalogItem.name.ilike(like) | CatalogItem.brand.ilike(like))
    if category:
        stmt = stmt.where(CatalogItem.category == category)
    wanted = set(platform) or None
    rows = []
    for item in db.scalars(stmt):
        d = _present(item, wanted)
        if not d["offers"]:
            continue
        if in_stock_only and d["lowest_price"] is None:
            continue
        lp = d["lowest_price"]
        if (min_price is not None and (lp is None or lp < min_price)) or \
           (max_price is not None and (lp is None or lp > max_price)):
            continue
        rows.append(d)
    key = {"relevance": lambda d: d["name"].lower(),
           "price_asc": lambda d: (d["lowest_price"] is None, d["lowest_price"] or 0),
           "price_desc": lambda d: (d["lowest_price"] is None, -(d["lowest_price"] or 0)),
           "discount": lambda d: -max((o["discount_pct"] for o in d["offers"]), default=0),
           "fastest": lambda d: min((o["delivery_minutes"] or 999 for o in d["offers"] if o["in_stock"]), default=999)}[sort]
    rows.sort(key=key)
    return {"total": len(rows), "items": rows[offset: offset + limit]}


@router.get("/compare/categories")
def comparison_categories(db: Session = Depends(get_db)):
    """Category tiles: name, product count and up to two sample images (in catalogue order)."""
    cats: dict[str, dict] = {}
    for item in db.scalars(select(CatalogItem).order_by(CatalogItem.id)):
        if not item.category:
            continue
        c = cats.setdefault(item.category, {"name": item.category, "count": 0, "images": []})
        c["count"] += 1
        if item.image_url and len(c["images"]) < 2:
            c["images"].append(item.image_url)
    return list(cats.values())


@router.get("/compare/items/{item_id}/history")
def history(item_id: int, db: Session = Depends(get_db)):
    if not db.get(CatalogItem, item_id):
        raise HTTPException(404, "Item not found")
    rows = db.execute(select(PriceHistory, Platform.slug).join(Platform).where(PriceHistory.catalog_item_id == item_id)
                      .order_by(PriceHistory.recorded_at)).all()
    return [{"platform": slug, "price": float(h.price), "in_stock": h.in_stock, "at": h.recorded_at.isoformat()}
            for h, slug in rows]
