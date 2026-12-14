"""Store and serve real observed prices."""
import logging
from datetime import timedelta

from sqlalchemy import delete, func, inspect, or_, select
from sqlalchemy.orm import Session

from ..models import IngestRun, ObservedPrice, utcnow
from ..scrapers.open_prices import OpenPricesSource

log = logging.getLogger("observed")
SOURCE = "open_prices"
MAX_AGE = timedelta(hours=12)        # it is a community service: do not hammer it


def ensure_schema(engine) -> None:
    """The table is only a download cache: if its columns changed, drop it and let it refill (no migration needed)."""
    table = ObservedPrice.__table__
    if inspect(engine).has_table(table.name):
        have = {c["name"] for c in inspect(engine).get_columns(table.name)}
        if have != {c.name for c in table.columns}:
            table.drop(engine)
            table.create(engine)
            with engine.begin() as con:
                con.execute(delete(IngestRun.__table__).where(IngestRun.source == SOURCE))


def sync(db: Session, force: bool = False, source=None) -> IngestRun | None:
    """Download and upsert. Returns None if the last good run is still fresh. On failure old rows are kept."""
    if not force and db.scalar(select(IngestRun.id).where(
            IngestRun.source == SOURCE, IngestRun.errors == 0, IngestRun.finished_at > utcnow() - MAX_AGE).limit(1)):
        return None
    run = IngestRun(source=SOURCE, records=0, errors=0, message="")
    try:
        # keyed by id: a record can show up on two pages if the data changes while we page through it
        rows = {r["id"]: r for r in (source or OpenPricesSource()).fetch()}
        for row in rows.values():
            db.merge(ObservedPrice(**row))
        if rows:                                               # drop entries removed or merged at the source
            db.execute(delete(ObservedPrice).where(ObservedPrice.id.not_in(list(rows)), ObservedPrice.platform != "mandi"))
        db.flush()                                             # surface database errors inside this try
        run.records = len(rows)
    except Exception as e:  # noqa: BLE001 - network or format problem: record it, keep what we have
        db.rollback()
        run.errors, run.message = 1, f"source failed: {e}"[:500]
        log.warning("open prices sync failed: %s", e)
    run.finished_at = utcnow()
    db.add(run)
    db.commit()
    return run


def _price(o: ObservedPrice) -> dict:
    return {"platform": o.platform, "store": o.store, "city": o.city, "price": float(o.price),
            "mrp": float(o.mrp) if o.mrp else None, "observed_on": o.observed_on.isoformat()}


def locations(db: Session) -> list[dict]:
    """Cities that have data, busiest first, with the average position of their stores (for "near me")."""
    o = ObservedPrice
    rows = db.execute(select(o.city, func.count(), func.count(o.product_code.distinct()), func.avg(o.lat), func.avg(o.lon))
                      .where(o.city != "").group_by(o.city).order_by(func.count().desc(), o.city))
    wholesale = set(db.scalars(select(o.city).where(o.platform == "mandi").distinct()))
    return [{"city": c, "observations": n, "products": p, "mandi": c in wholesale,
             "lat": round(float(lat), 4) if lat is not None else None,
             "lon": round(float(lon), 4) if lon is not None else None} for c, n, p, lat, lon in rows]


def listing(db: Session, q: str = "", platform: str = "", limit: int = 24, offset: int = 0, city: str = "") -> dict:
    """Products (grouped by barcode) with the latest price seen at each seller."""
    stmt = select(ObservedPrice).order_by(ObservedPrice.observed_on.desc(), ObservedPrice.id.desc())
    if q:
        stmt = stmt.where(or_(ObservedPrice.title.icontains(q, autoescape=True),
                              ObservedPrice.brand.icontains(q, autoescape=True)))
    if city:
        stmt = stmt.where(ObservedPrice.city == city)
    groups: dict[str, list[ObservedPrice]] = {}
    for row in db.scalars(stmt):
        groups.setdefault(row.product_code, []).append(row)

    items = []
    for code, rows in groups.items():                          # rows are newest first
        latest = {}
        for r in rows:
            latest.setdefault(r.platform if r.platform != "store" else r.store, r)
        if platform and not any(r.platform == platform for r in latest.values()):
            continue
        prices = sorted(latest.values(), key=lambda r: r.price)
        head = rows[0]
        items.append({"code": code, "title": head.title, "brand": head.brand, "quantity": head.quantity,
                      "image_url": head.image_url, "source_url": head.source_url,
                      "latest": head.observed_on.isoformat(), "comparable": len(prices) > 1,
                      "prices": [_price(r) for r in prices]})
    items.sort(key=lambda i: (i["comparable"], i["latest"]), reverse=True)
    return {"total": len(items), "items": items[offset:offset + limit]}
