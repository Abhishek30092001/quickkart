"""Vendor dashboard API. Every query is scoped to the authenticated vendor (no cross-vendor access)."""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import approved_vendor, require_role
from ..models import Category, Commission, Inventory, OrderItem, Product, User, Vendor, VendorOrder
from ..schemas import OrderItemOut, ProductIn, ProductOut, ProductUpdate, StatusIn, VendorOrderOut
from ..services import orders as order_svc
from .shop import product_out

router = APIRouter(prefix="/api/vendor", tags=["vendor"])


def vendor_order_out(vo: VendorOrder, show_money_split: bool = False, with_customer: bool = False) -> VendorOrderOut:
    c = vo.commission
    return VendorOrderOut(
        id=vo.id, order_id=vo.order_id, vendor_id=vo.vendor_id, vendor=vo.vendor.shop_name, status=vo.status,
        subtotal=vo.subtotal, items=[OrderItemOut.model_validate(i) for i in vo.items],
        commission=c.amount if c and show_money_split else None,
        vendor_payout=c.vendor_payout if c and show_money_split else None,
        settled=bool(c.settled_at) if c and show_money_split else None,
        customer=vo.order.customer.name if with_customer else None,
        shipping_address=vo.order.shipping_address if with_customer else None)


def _own_product(db: Session, vendor: Vendor, pid: int) -> Product:
    p = db.get(Product, pid)
    if not p or p.vendor_id != vendor.id:
        raise HTTPException(404, "Product not found")
    return p


def _check_category(db: Session, category_id: int | None):
    if category_id is not None and not db.get(Category, category_id):
        raise HTTPException(422, "Unknown category_id")


@router.get("/me")
def me(user: User = Depends(require_role("vendor"))):
    v = user.vendor
    return {"id": v.id, "shop_name": v.shop_name, "status": v.status, "commission_rate": float(v.commission_rate)}


@router.get("/products", response_model=list[ProductOut])
def my_products(vendor: Vendor = Depends(approved_vendor), db: Session = Depends(get_db)):
    return [product_out(p) for p in db.scalars(select(Product).where(Product.vendor_id == vendor.id).order_by(Product.id.desc()))]


@router.post("/products", response_model=ProductOut, status_code=201)
def create_product(body: ProductIn, vendor: Vendor = Depends(approved_vendor), db: Session = Depends(get_db)):
    _check_category(db, body.category_id)
    p = Product(vendor_id=vendor.id, name=body.name, description=body.description, image_url=body.image_url,
                price=body.price, category_id=body.category_id, inventory=Inventory(quantity=body.stock))
    db.add(p)
    db.commit()
    return product_out(p)


@router.put("/products/{pid}", response_model=ProductOut)
def update_product(pid: int, body: ProductUpdate, vendor: Vendor = Depends(approved_vendor), db: Session = Depends(get_db)):
    p = _own_product(db, vendor, pid)
    data = body.model_dump(exclude_unset=True)
    if "category_id" in data:
        _check_category(db, data["category_id"])
    stock = data.pop("stock", None)
    for k, v in data.items():
        setattr(p, k, v)
    if stock is not None:
        if p.inventory:
            p.inventory.quantity = stock
        else:
            p.inventory = Inventory(quantity=stock)
    db.commit()
    return product_out(p)


@router.delete("/products/{pid}", status_code=204)
def delete_product(pid: int, vendor: Vendor = Depends(approved_vendor), db: Session = Depends(get_db)):
    p = _own_product(db, vendor, pid)
    # Past order items keep a name/price snapshot, so deleting is safe; null the FK first.
    for oi in db.scalars(select(OrderItem).where(OrderItem.product_id == pid)):
        oi.product_id = None
    db.delete(p)
    db.commit()


@router.get("/orders", response_model=list[VendorOrderOut])
def my_orders(vendor: Vendor = Depends(approved_vendor), db: Session = Depends(get_db)):
    rows = db.scalars(select(VendorOrder).where(VendorOrder.vendor_id == vendor.id).order_by(VendorOrder.id.desc()))
    return [vendor_order_out(vo, show_money_split=True, with_customer=True) for vo in rows]


@router.patch("/orders/{vo_id}/status", response_model=VendorOrderOut)
def set_status(vo_id: int, body: StatusIn, vendor: Vendor = Depends(approved_vendor), db: Session = Depends(get_db)):
    vo = db.get(VendorOrder, vo_id)
    if not vo or vo.vendor_id != vendor.id:
        raise HTTPException(404, "Order not found")
    vo = order_svc.update_vendor_order_status(db, vo, body.status)
    return vendor_order_out(vo, show_money_split=True, with_customer=True)


@router.get("/earnings")
def earnings(vendor: Vendor = Depends(approved_vendor), db: Session = Depends(get_db)):
    rows = db.scalars(select(Commission).join(VendorOrder).where(Commission.vendor_id == vendor.id,
                                                                 VendorOrder.status != "cancelled")).all()
    z = Decimal(0)
    return {"gross": float(sum((c.vendor_payout + c.amount for c in rows), z)),
            "commission": float(sum((c.amount for c in rows), z)),
            "net": float(sum((c.vendor_payout for c in rows), z)),
            "paid_out": float(sum((c.vendor_payout for c in rows if c.settled_at), z)),
            "pending_payout": float(sum((c.vendor_payout for c in rows if not c.settled_at), z))}
