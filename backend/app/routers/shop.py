"""Customer-facing marketplace API."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..deps import require_role
from ..models import Category, Order, Product, User, Vendor
from ..schemas import CategoryOut, CheckoutIn, OrderOut, ProductOut
from ..services import orders as order_svc

router = APIRouter(prefix="/api", tags=["shop"])


def product_out(p: Product) -> ProductOut:
    return ProductOut(id=p.id, name=p.name, description=p.description, image_url=p.image_url, price=p.price,
                      stock=p.inventory.quantity if p.inventory else 0, is_active=p.is_active,
                      category_id=p.category_id, category=p.category.name if p.category else None,
                      vendor_id=p.vendor_id, vendor=p.vendor.shop_name)


def order_out(o: Order, only_vendor_id: int | None = None, with_customer: bool = False, show_split: bool = False) -> OrderOut:
    from .vendor import vendor_order_out  # local import avoids a cycle
    parts = [vendor_order_out(vo, show_money_split=show_split)
             for vo in o.vendor_orders if only_vendor_id in (None, vo.vendor_id)]
    return OrderOut(id=o.id, status=o.status, total=o.total, shipping_address=o.shipping_address,
                    created_at=o.created_at, payment_method=o.payment.method if o.payment else None,
                    payment_status=o.payment.status if o.payment else None,
                    customer=o.customer.name if with_customer else None, parts=parts)


@router.get("/categories", response_model=list[CategoryOut])
def categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.name)).all()


@router.get("/products")
def list_products(q: str = Query("", max_length=100), category_id: int | None = None, vendor_id: int | None = None,
                  min_price: float | None = Query(None, ge=0), max_price: float | None = Query(None, ge=0),
                  in_stock: bool = False,
                  sort: Literal["newest", "price_asc", "price_desc", "name"] = "newest",
                  limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                  db: Session = Depends(get_db)):
    stmt = (select(Product).join(Vendor).where(Product.is_active, Vendor.status == "approved")
            .options(selectinload(Product.inventory), selectinload(Product.category), selectinload(Product.vendor)))
    for term in q.lower().split():
        stmt = stmt.where(func.lower(Product.name).contains(term) | func.lower(Product.description).contains(term))
    if category_id:
        stmt = stmt.where(Product.category_id == category_id)
    if vendor_id:
        stmt = stmt.where(Product.vendor_id == vendor_id)
    if min_price is not None:
        stmt = stmt.where(Product.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.price <= max_price)
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    order = {"newest": Product.id.desc(), "price_asc": Product.price.asc(), "price_desc": Product.price.desc(),
             "name": Product.name.asc()}[sort]
    items = [product_out(p) for p in db.scalars(stmt.order_by(order).limit(limit).offset(offset))]
    if in_stock:
        items = [i for i in items if i.stock > 0]
    return {"total": total, "items": items}


@router.get("/products/{product_id}", response_model=ProductOut)
def product_detail(product_id: int, db: Session = Depends(get_db)):
    p = db.get(Product, product_id)
    if not p or not p.is_active or p.vendor.status != "approved":
        raise HTTPException(404, "Product not found")
    return product_out(p)


@router.post("/orders", response_model=OrderOut, status_code=201)
def checkout(body: CheckoutIn, user: User = Depends(require_role("customer")), db: Session = Depends(get_db)):
    order = order_svc.place_order(db, user, [(i.product_id, i.quantity) for i in body.items],
                                  body.shipping_address, body.payment_method)
    return order_out(order)


@router.get("/orders", response_model=list[OrderOut])
def my_orders(user: User = Depends(require_role("customer")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Order).where(Order.customer_id == user.id).order_by(Order.id.desc()))
    return [order_out(o) for o in rows]


@router.get("/orders/{order_id}", response_model=OrderOut)
def my_order(order_id: int, user: User = Depends(require_role("customer")), db: Session = Depends(get_db)):
    o = db.get(Order, order_id)
    if not o or o.customer_id != user.id:          # 404 not 403: don't leak existence of other people's orders
        raise HTTPException(404, "Order not found")
    return order_out(o)
