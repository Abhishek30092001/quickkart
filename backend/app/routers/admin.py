import re

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import scheduler
from ..db import get_db
from ..deps import require_role
from ..models import Category, IngestRun, Order, OrderItem, Product, Vendor
from ..schemas import CategoryIn, CategoryOut, OrderOut, ProductOut, VendorOut, VendorReview
from ..services import dashboard as dashboard_svc
from ..services import orders as order_svc
from .shop import order_out, product_out

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_role("admin"))])


def _vendor_out(db: Session, v: Vendor) -> VendorOut:
    n = db.scalar(select(func.count()).select_from(Product).where(Product.vendor_id == v.id))
    return VendorOut(id=v.id, shop_name=v.shop_name, description=v.description, status=v.status,
                     commission_rate=float(v.commission_rate), owner_email=v.user.email, owner_name=v.user.name,
                     product_count=n)


@router.get("/vendors", response_model=list[VendorOut])
def vendors(status: str | None = None, db: Session = Depends(get_db)):
    stmt = select(Vendor).order_by(Vendor.id)
    if status:
        stmt = stmt.where(Vendor.status == status)
    return [_vendor_out(db, v) for v in db.scalars(stmt)]


@router.patch("/vendors/{vendor_id}", response_model=VendorOut)
def review_vendor(vendor_id: int, body: VendorReview, db: Session = Depends(get_db)):
    v = db.get(Vendor, vendor_id)
    if not v:
        raise HTTPException(404, "Vendor not found")
    if body.status:
        v.status = body.status
    if body.commission_rate is not None:      # applies to FUTURE orders; past ones keep their snapshot
        v.commission_rate = body.commission_rate
    db.commit()
    return _vendor_out(db, v)


# ---- categories
def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@router.post("/categories", response_model=CategoryOut, status_code=201)
def add_category(body: CategoryIn, db: Session = Depends(get_db)):
    c = Category(name=body.name.strip(), slug=_slug(body.name))
    db.add(c)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Category already exists")
    return c


@router.put("/categories/{cid}", response_model=CategoryOut)
def rename_category(cid: int, body: CategoryIn, db: Session = Depends(get_db)):
    c = db.get(Category, cid)
    if not c:
        raise HTTPException(404, "Category not found")
    c.name, c.slug = body.name.strip(), _slug(body.name)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Category already exists")
    return c


@router.delete("/categories/{cid}", status_code=204)
def delete_category(cid: int, db: Session = Depends(get_db)):
    c = db.get(Category, cid)
    if not c:
        raise HTTPException(404, "Category not found")
    if db.scalar(select(func.count()).select_from(Product).where(Product.category_id == cid)):
        raise HTTPException(409, "Category still has products")
    db.delete(c)
    db.commit()


# ---- products & orders
@router.get("/products", response_model=list[ProductOut])
def all_products(db: Session = Depends(get_db)):
    return [product_out(p) for p in db.scalars(select(Product).order_by(Product.id.desc()))]


@router.patch("/products/{pid}/active", response_model=ProductOut)
def set_active(pid: int, active: bool, db: Session = Depends(get_db)):
    p = db.get(Product, pid)
    if not p:
        raise HTTPException(404, "Product not found")
    p.is_active = active
    db.commit()
    return product_out(p)


@router.delete("/products/{pid}", status_code=204)
def delete_product(pid: int, db: Session = Depends(get_db)):
    p = db.get(Product, pid)
    if not p:
        raise HTTPException(404, "Product not found")
    for item in db.scalars(select(OrderItem).where(OrderItem.product_id == pid)):
        item.product_id = None                       # order history keeps its own name/price snapshot
    db.delete(p)
    db.commit()


@router.get("/orders", response_model=list[OrderOut])
def all_orders(db: Session = Depends(get_db)):
    return [order_out(o, with_customer=True, show_split=True) for o in db.scalars(select(Order).order_by(Order.id.desc()))]


@router.post("/settlements/run")
def run_settlement(db: Session = Depends(get_db)):
    """Pays out every delivered, not-yet-settled vendor order (vendor_payout = subtotal - commission)."""
    result = order_svc.settle(db)
    return [{**r, "payout": float(r["payout"]), "commission": float(r["commission"])} for r in result]


# ---- price-comparison data pipeline
@router.post("/refresh-prices")
def refresh_prices():
    return scheduler.refresh_prices()


@router.post("/refresh-real-prices")
def refresh_real_prices():
    return scheduler.sync_observed(force=True)


@router.get("/dashboard")
def dashboard(days: int = Query(7, ge=1, le=90), db: Session = Depends(get_db)):
    return dashboard_svc.summary(db, days)


@router.get("/customers")
def customers(db: Session = Depends(get_db)):
    return dashboard_svc.customers(db)


@router.get("/payments")
def payments(db: Session = Depends(get_db)):
    return dashboard_svc.payments(db)


@router.get("/ingest-runs")
def ingest_runs(db: Session = Depends(get_db)):
    rows = db.scalars(select(IngestRun).order_by(IngestRun.id.desc()).limit(20))
    return [{"id": r.id, "source": r.source, "started_at": r.started_at.isoformat(), "records": r.records,
             "errors": r.errors, "message": r.message} for r in rows]
