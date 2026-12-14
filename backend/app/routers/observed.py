"""Real observed prices (public)."""
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..services import observed

router = APIRouter(prefix="/api", tags=["real prices"])


@router.get("/observed")
def observed_prices(q: str = Query("", max_length=100),
                    platform: Literal["", "blinkit", "zepto", "instamart", "bigbasket", "store", "mandi"] = "",
                    limit: int = Query(24, ge=1, le=100), offset: int = Query(0, ge=0),
                    city: str = Query("", max_length=120), db: Session = Depends(get_db)):
    return observed.listing(db, q.strip(), platform, limit, offset, city)


@router.get("/locations")
def locations(db: Session = Depends(get_db)):
    return observed.locations(db)
