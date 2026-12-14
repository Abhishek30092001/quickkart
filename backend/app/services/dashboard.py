"""Numbers for the admin dashboard. Days are Indian calendar days; aggregation is done in Python so it behaves
the same on SQLite and PostgreSQL (for large volumes, move it into SQL GROUP BY)."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..models import (Commission, IngestRun, ObservedPrice, Order, Payment, Product, User, Vendor, VendorOrder, utcnow)
from . import observed

IST = timezone(timedelta(hours=5, minutes=30))
SAMPLE_PREFIX = "DEMO-"          # payment reference of seeded sample orders


def _money(values) -> float:
    return float(sum(values, Decimal(0)))


def _change(current: float, previous: float) -> float | None:
    return round((current - previous) / previous * 100, 1) if previous else None


def summary(db: Session, days: int) -> dict:
    today = utcnow().astimezone(IST).date()
    first = today - timedelta(days=days - 1)
    start = datetime.combine(first, datetime.min.time(), IST).astimezone(timezone.utc)
    prev_start = start - timedelta(days=days)

    orders = list(db.scalars(select(Order).where(Order.created_at >= prev_start)
                             .options(selectinload(Order.vendor_orders).selectinload(VendorOrder.commission))))
    current = [o for o in orders if o.created_at >= start]
    previous = [o for o in orders if o.created_at < start]
    sales = lambda rows: _money(o.total for o in rows if o.status != "cancelled")

    series = {first + timedelta(days=i): [Decimal(0), 0] for i in range(days)}
    by_vendor: dict[int, list] = defaultdict(lambda: [Decimal(0), 0])
    commission = Decimal(0)
    for o in current:
        day = series.get(o.created_at.astimezone(IST).date())
        if day:
            day[1] += 1
            if o.status != "cancelled":
                day[0] += o.total
        for vo in o.vendor_orders:
            if vo.status != "cancelled":
                by_vendor[vo.vendor_id][0] += vo.subtotal
                by_vendor[vo.vendor_id][1] += 1
                commission += vo.commission.amount if vo.commission else Decimal(0)

    def counted(model, *where):
        total = db.scalar(select(func.count()).select_from(model).where(*where))
        new = db.scalar(select(func.count()).select_from(model).where(model.created_at >= start, *where))
        before = db.scalar(select(func.count()).select_from(model).where(
            model.created_at >= prev_start, model.created_at < start, *where))
        return {"value": total, "new": new, "change": _change(new, before)}

    vendors = {v.id: v for v in db.scalars(select(Vendor))}
    status = {s: sum(v.status == s for v in vendors.values()) for s in ("approved", "pending", "rejected")}
    top = sorted(by_vendor.items(), key=lambda kv: kv[1][0], reverse=True)[:5]
    recent = db.scalars(select(Order).order_by(Order.created_at.desc(), Order.id.desc()).limit(6))
    newest = db.scalars(select(User).where(User.role != "admin").order_by(User.created_at.desc(), User.id.desc()).limit(5))
    payouts = dict(db.execute(select(Commission.settled_at.is_not(None), func.sum(Commission.vendor_payout))
                              .join(VendorOrder).where(VendorOrder.status == "delivered")
                              .group_by(Commission.settled_at.is_not(None))).all())

    latest_runs: dict[str, IngestRun] = {}
    for run in db.scalars(select(IngestRun).order_by(IngestRun.id.desc()).limit(100)):
        latest_runs.setdefault(run.source, run)
    cities = observed.locations(db)

    return {
        "days": days,
        "sales": {"value": sales(current), "change": _change(sales(current), sales(previous))},
        "orders": {"value": len(current), "change": _change(len(current), len(previous))},
        "vendors": counted(Vendor), "customers": counted(User, User.role == "customer"), "products": counted(Product),
        "series": [{"date": d.isoformat(), "sales": float(v[0]), "orders": v[1]} for d, v in series.items()],
        "recent_orders": [{"id": o.id, "customer": db.get(User, o.customer_id).name, "total": float(o.total),
                           "status": o.status, "created_at": o.created_at.isoformat(),
                           "vendors": ", ".join(vendors[vo.vendor_id].shop_name for vo in o.vendor_orders)} for o in recent],
        "top_vendors": [{"shop_name": vendors[i].shop_name, "sales": float(v[0]), "orders": v[1]} for i, v in top],
        "vendor_status": status,
        "registrations": [{"name": u.vendor.shop_name if u.vendor else u.name, "email": u.email, "role": u.role,
                           "status": u.vendor.status if u.vendor else "active", "created_at": u.created_at.isoformat()}
                          for u in newest],
        "finance": {"commission": float(commission), "pending_payout": float(payouts.get(False) or 0),
                    "paid_out": float(payouts.get(True) or 0)},
        "sample_orders": db.scalar(select(func.count()).select_from(Payment)
                                   .where(Payment.provider_ref.startswith(SAMPLE_PREFIX))),
        "data": {"observations": db.scalar(select(func.count()).select_from(ObservedPrice)),
                 "cities": [{"city": c["city"], "observations": c["observations"]} for c in cities[:6]],
                 "city_count": len(cities),
                 "sources": [{"source": r.source, "ok": r.errors == 0, "records": r.records,
                              "at": r.started_at.isoformat()} for r in latest_runs.values()]},
    }


def customers(db: Session) -> list[dict]:
    spent = dict((uid, (n, total)) for uid, n, total in db.execute(
        select(Order.customer_id, func.count(), func.sum(Order.total)).where(Order.status != "cancelled")
        .group_by(Order.customer_id)).all())
    rows = db.scalars(select(User).where(User.role == "customer").order_by(User.created_at.desc()).limit(200))
    return [{"id": u.id, "name": u.name, "email": u.email, "joined": u.created_at.isoformat(),
             "orders": spent.get(u.id, (0, 0))[0], "spent": float(spent.get(u.id, (0, 0))[1] or 0)} for u in rows]


def payments(db: Session) -> list[dict]:
    rows = db.scalars(select(Payment).order_by(Payment.created_at.desc(), Payment.id.desc()).limit(200))
    return [{"id": p.id, "order_id": p.order_id, "amount": float(p.amount), "method": p.method, "status": p.status,
             "reference": p.provider_ref, "created_at": p.created_at.isoformat()} for p in rows]
