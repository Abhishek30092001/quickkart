"""Price comparison API (public)."""
import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import CatalogItem, ObservedPrice, Platform, PriceHistory, ProductPrice
from ..services import catalogue
from ..services.assistant import _AISLE

router = APIRouter(prefix="/api", tags=["compare"])


@router.get("/platforms")
def platforms(db: Session = Depends(get_db)):
    listed = set(db.scalars(select(ProductPrice.platform_id).distinct()))      # hide platforms we have no price for
    return [{"id": p.id, "name": p.name, "slug": p.slug, "color": p.color}
            for p in db.scalars(select(Platform).order_by(Platform.name)) if p.id in listed]


def _facets(items: list[dict]) -> dict:
    """What the filter panel can offer for these results, with counts."""
    sellers: dict[str, dict] = {}
    brands: dict[str, dict] = {}
    for item in items:
        for o in item["offers"]:
            s = sellers.setdefault(o["platform_slug"], {"slug": o["platform_slug"], "name": o["platform"],
                                                       "color": o["color"], "count": 0, "minutes": None})
            s["count"] += 1
            if o["delivery_minutes"]:
                s["minutes"] = min(s["minutes"] or 999, o["delivery_minutes"])
        if item["brand"]:
            b = brands.setdefault(item["brand"].lower(), {"name": item["brand"], "count": 0, "image": ""})
            b["count"] += 1
            b["image"] = b["image"] or item["image_url"]
    offers = [o for i in items for o in i["offers"]]
    return {"platforms": sorted(sellers.values(), key=lambda s: -s["count"]),
            "brands": sorted(brands.values(), key=lambda b: (-b["count"], b["name"].lower())),
            # delivery times and stock exist only for feed or demo data
            "has_times": any(o["delivery_minutes"] for o in offers),
            "has_stock": any(o["delivery_minutes"] or not o["in_stock"] for o in offers)}


def _relevance(q: str):
    words, aisle = q.split(), _AISLE.get(q)

    def key(d: dict):
        text = f"{d['name']} {d['brand']}".lower()
        whole = all(re.search(rf"\b{re.escape(w)}(s|es)?\b", text) for w in words)
        named = all(w in d["name"].lower() for w in words)        # "maggi" in the name beats a Maggi-brand sauce
        return (d["category"] != aisle if aisle else False, not whole, not named, -len(d["offers"]), d["name"].lower())
    return key


@router.get("/compare/search")
def search(q: str = Query("", max_length=100),
           platform: list[str] = Query(default=[]),
           brand: list[str] = Query(default=[]),
           city: str = Query("", max_length=120),
           in_stock_only: bool = False,
           discounted: bool = False,
           max_minutes: int | None = Query(None, ge=1),
           min_price: float | None = Query(None, ge=0),
           max_price: float | None = Query(None, ge=0),
           category: str | None = None,
           sort: Literal["relevance", "price_asc", "price_desc", "unit_price", "discount", "fastest"] = "relevance",
           limit: int = Query(24, ge=1, le=100), offset: int = Query(0, ge=0),
           db: Session = Depends(get_db)):
    q = q.strip().lower()
    pool = [d for d in catalogue.load(db, city)
            if all(t in f"{d['name']} {d['brand']}".lower() for t in q.split())      # every word, in name or brand
            and (not category or d["category"] == category)]
    wanted, brands = set(platform), {b.lower() for b in brand}
    rows = []
    for d in pool:
        if brands and d["brand"].lower() not in brands:
            continue
        if wanted:
            d = catalogue.summarise(d, [o for o in d["offers"] if o["platform_slug"] in wanted])
        lp = d["lowest_price"]
        if not d["offers"] or (in_stock_only and lp is None) or (discounted and not d["discount_pct"]):
            continue
        if max_minutes and not any(o["in_stock"] and (o["delivery_minutes"] or 999) <= max_minutes for o in d["offers"]):
            continue
        if (min_price is not None and (lp is None or lp < min_price)) or \
           (max_price is not None and (lp is None or lp > max_price)):
            continue
        rows.append(d)

    def per_unit(d):
        values = [o["unit_price"] for o in d["offers"] if o["unit_price"] is not None]
        return (not values, min(values, default=0))

    rows.sort(key={"relevance": _relevance(q),
                   "price_asc": lambda d: (d["lowest_price"] is None, d["lowest_price"] or 0),
                   "price_desc": lambda d: (d["lowest_price"] is None, -(d["lowest_price"] or 0)),
                   "unit_price": per_unit,
                   "discount": lambda d: -d["discount_pct"],
                   "fastest": lambda d: min((o["delivery_minutes"] or 999 for o in d["offers"] if o["in_stock"]),
                                            default=999)}[sort])
    return {"total": len(rows), "items": rows[offset: offset + limit], "facets": _facets(pool)}


@router.get("/compare/home")
def home(city: str = Query("", max_length=120), db: Session = Depends(get_db)):
    items = catalogue.load(db, city)
    facets = _facets(items)
    deals = sorted((d for d in items if d["discount_pct"]), key=lambda d: (-d["discount_pct"], d["name"].lower()))
    return {"total": len(items), "sellers": facets["platforms"], "brands": facets["brands"][:14],
            "deals": deals[:12], "deal_count": len(deals),
            "local": sorted(items, key=lambda d: d["name"].lower())[:24] if city else []}


@router.get("/compare/items")
def items_by_id(id: list[int] = Query(default=[]), city: str = Query("", max_length=120), db: Session = Depends(get_db)):
    """Saved products (favourites, alerts, basket), in the order asked for."""
    found = {d["id"]: d for d in catalogue.load(db, city)}
    return [found[i] for i in id[:100] if i in found]


def _records(db: Session, item: dict, city: str) -> list[dict]:
    """Every price known for a product, oldest first."""
    names = {p.slug: p.name for p in db.scalars(select(Platform))}
    if settings.REAL_CATALOGUE and item["code"]:
        stmt = select(ObservedPrice).where(ObservedPrice.product_code == item["code"])
        if city:
            stmt = stmt.where(ObservedPrice.city == city)
        return [{"platform": r.platform, "name": names.get(r.platform, r.platform), "price": float(r.price),
                 "at": r.observed_on.isoformat(), "where": ", ".join(x for x in (r.store, r.city) if x)}
                for r in db.scalars(stmt.order_by(ObservedPrice.observed_on, ObservedPrice.id))]
    rows = db.execute(select(PriceHistory, Platform.slug).join(Platform)
                      .where(PriceHistory.catalog_item_id == item["id"]).order_by(PriceHistory.recorded_at)).all()
    return [{"platform": slug, "name": names.get(slug, slug), "price": float(h.price),
             "at": h.recorded_at.isoformat(), "where": ""} for h, slug in rows]


@router.get("/compare/items/{item_id}")
def item_detail(item_id: int, city: str = Query("", max_length=120), db: Session = Depends(get_db)):
    everywhere = {d["id"]: d for d in catalogue.load(db)}
    if item_id not in everywhere:
        raise HTTPException(404, "Item not found")
    local = {d["id"]: d for d in catalogue.load(db, city)} if city else everywhere
    item = local.get(item_id) or everywhere[item_id]
    here = item_id in local
    similar = sorted((d for d in local.values() if d["category"] == item["category"] and d["id"] != item_id),
                     key=lambda d: (d["brand"] != item["brand"], -len(d["offers"]), d["name"].lower()))
    return {"item": item, "in_city": here, "history": _records(db, item, city if here else ""), "similar": similar[:8]}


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
