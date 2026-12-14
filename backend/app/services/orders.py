"""Checkout: vendor-wise order splitting, commission calculation, settlement.

Flow
  place_order  -> 1 Order, N VendorOrders (one per vendor in the cart), M OrderItems,
                  1 Payment, N Commissions (rate snapshotted from the vendor at purchase time).
  vendor updates its VendorOrder status; Order.status is derived from its children.
  settle       -> delivered, unsettled commissions are marked settled and totalled per vendor.
"""
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Commission, Inventory, Order, OrderItem, Payment, Product, User, Vendor, VendorOrder

TWO = Decimal("0.01")
TRANSITIONS = {
    "pending": {"confirmed", "cancelled"},
    "confirmed": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


def money(x: Decimal) -> Decimal:
    return x.quantize(TWO, rounding=ROUND_HALF_UP)


def place_order(db: Session, customer: User, lines: list[tuple[int, int]], address: str, method: str) -> Order:
    """lines: [(product_id, qty)]. Whole checkout is one transaction: any failure rolls everything back."""
    merged: dict[int, int] = defaultdict(int)
    for pid, qty in lines:
        merged[pid] += qty

    # lock rows for stock check (no-op on SQLite, real row locks on PostgreSQL)
    products = {p.id: p for p in db.scalars(
        select(Product).where(Product.id.in_(merged)).with_for_update())}
    by_vendor: dict[int, list[tuple[Product, int]]] = defaultdict(list)
    for pid, qty in merged.items():
        p = products.get(pid)
        if p is None or not p.is_active or p.vendor.status != "approved":
            raise HTTPException(400, f"Product {pid} is not available")
        inv = db.get(Inventory, pid)
        if inv is None or inv.quantity < qty:
            raise HTTPException(409, f"Insufficient stock for '{p.name}' (have {inv.quantity if inv else 0})")
        inv.quantity -= qty
        by_vendor[p.vendor_id].append((p, qty))

    order = Order(customer_id=customer.id, total=Decimal("0"), shipping_address=address)
    db.add(order)
    total = Decimal("0")
    for vendor_id, items in by_vendor.items():
        vendor = db.get(Vendor, vendor_id)
        subtotal = money(sum((p.price * q for p, q in items), Decimal("0")))
        vo = VendorOrder(vendor_id=vendor_id, subtotal=subtotal)
        vo.items = [OrderItem(product_id=p.id, product_name=p.name, unit_price=p.price, quantity=q) for p, q in items]
        fee = money(subtotal * vendor.commission_rate)
        vo.commission = Commission(vendor_id=vendor_id, rate=vendor.commission_rate, amount=fee,
                                   vendor_payout=subtotal - fee)
        order.vendor_orders.append(vo)
        total += subtotal
    order.total = money(total)
    order.payment = Payment(amount=order.total, method=method, status="captured",
                            provider_ref=f"MOCK-{uuid.uuid4().hex[:12]}")
    db.commit()
    return order


def derive_order_status(order: Order) -> str:
    states = {vo.status for vo in order.vendor_orders}
    if states == {"cancelled"}:
        return "cancelled"
    live = states - {"cancelled"}
    if live == {"delivered"}:
        return "delivered"
    if live == {"pending"}:
        return "pending"
    if "shipped" in live or "delivered" in live:
        return "shipped"
    return "confirmed"


def update_vendor_order_status(db: Session, vo: VendorOrder, new_status: str) -> VendorOrder:
    if new_status not in TRANSITIONS.get(vo.status, set()):
        raise HTTPException(400, f"Cannot move from '{vo.status}' to '{new_status}'")
    if new_status == "cancelled":                       # give stock back
        for it in vo.items:
            if it.product_id and (inv := db.get(Inventory, it.product_id)):
                inv.quantity += it.quantity
    vo.status = new_status
    db.flush()
    vo.order.status = derive_order_status(vo.order)
    db.commit()
    return vo


def settle(db: Session) -> list[dict]:
    """Pay out delivered, unsettled vendor orders. Returns per-vendor totals."""
    rows = db.scalars(select(Commission).join(VendorOrder).where(
        Commission.settled_at.is_(None), VendorOrder.status == "delivered"))
    now = datetime.now(timezone.utc)
    totals: dict[int, dict] = {}
    for c in rows:
        c.settled_at = now
        t = totals.setdefault(c.vendor_id, {"vendor_id": c.vendor_id, "orders": 0,
                                           "payout": Decimal("0"), "commission": Decimal("0")})
        t["orders"] += 1
        t["payout"] += c.vendor_payout
        t["commission"] += c.amount
    db.commit()
    return list(totals.values())
