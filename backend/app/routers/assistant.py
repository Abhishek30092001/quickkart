"""Smart shopping-list API (public)."""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import CatalogItem, Platform, ProductPrice
from ..services import assistant as svc
from .compare import _present

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


class ListIn(BaseModel):
    text: str = Field(min_length=2, max_length=1000)


class PickIn(BaseModel):
    item_id: int
    quantity: int = Field(ge=1, le=svc.MAX_QTY)


class PlanIn(BaseModel):
    items: list[PickIn] = Field(min_length=1, max_length=svc.MAX_ITEMS)


def _catalogue(db: Session) -> list[dict]:
    stmt = select(CatalogItem).options(selectinload(CatalogItem.prices).selectinload(ProductPrice.platform))
    return [_present(i, None) for i in db.scalars(stmt)]


def _fees(db: Session) -> dict[str, float]:
    return {p.slug: float(p.delivery_fee or Decimal(0)) for p in db.scalars(select(Platform))}


def _brief(i: dict) -> dict:
    return {"id": i["id"], "name": i["name"], "image_url": i["image_url"], "lowest_price": i["lowest_price"]}


@router.post("/shopping-list")
def shopping_list(body: ListIn, db: Session = Depends(get_db)):
    parsed, parser = svc.parse(body.text)
    catalogue = _catalogue(db)
    lines, basket = [], []
    for query, qty in parsed:
        hits = svc.match(query, catalogue)
        lines.append({"query": query, "quantity": qty, "match": _brief(hits[0]) if hits else None,
                      "alternatives": [_brief(h) for h in hits]})
        if hits:
            basket.append((hits[0], qty))
    return {"parser": parser, "items": lines, "plans": svc.optimise(basket, _fees(db)) if basket else None}


@router.post("/plan")
def plan(body: PlanIn, db: Session = Depends(get_db)):
    """Re-optimise after the user swaps a product."""
    by_id = {i["id"]: i for i in _catalogue(db)}
    if missing := [p.item_id for p in body.items if p.item_id not in by_id]:
        raise HTTPException(404, f"Unknown item ids: {missing}")
    return svc.optimise([(by_id[p.item_id], p.quantity) for p in body.items], _fees(db))
