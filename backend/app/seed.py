"""Demo data: platform list, price comparison catalogue, categories, 2 approved vendors (+1 pending),
7 products, 1 customer, 1 admin. Idempotent."""
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import (Category, Commission, Inventory, Order, OrderItem, Payment, Platform, Product, User, Vendor,
                     VendorOrder)
from .scrapers.mock import MockSource
from .security import hash_password
from .services.ingest import run_source
from .services.orders import money
from .services.publish import unpublish

# (name, slug, colour, demo delivery fee in rupees)
PLATFORMS = [("Blinkit", "blinkit", "#f8cb46", 25), ("Zepto", "zepto", "#7b2cbf", 30),
             ("Swiggy Instamart", "instamart", "#fc8019", 20), ("BigBasket Now", "bigbasket", "#6ab04c", 35)]
CATEGORIES = ["Electronics", "Fashion", "Home & Kitchen", "Books", "Grocery"]
PW = "Password@123"


def seed(db: Session) -> None:
    demo_prices = "mock" in settings.PRICE_SOURCES
    for name, slug, color, fee in PLATFORMS:
        platform = db.scalar(select(Platform).where(Platform.slug == slug))
        if platform is None:
            db.add(Platform(name=name, slug=slug, color=color, delivery_fee=Decimal(fee)))
        elif demo_prices:
            platform.delivery_fee = Decimal(fee)          # real-data mode sets these to zero
    db.commit()
    from .models import CatalogItem
    if demo_prices:
        unpublish(db)
    if demo_prices and not db.scalar(select(CatalogItem).limit(1)):
        run_source(db, MockSource(jitter=False))      # exact sample prices from the brief

    if db.scalar(select(User).limit(1)):
        return
    cats = {n: Category(name=n, slug=n.lower().replace(" & ", "-").replace(" ", "-")) for n in CATEGORIES}
    db.add_all(cats.values())
    pw_hash = hash_password(PW)      # one hash reused: scrypt is deliberately slow
    admin = User(email="admin@bpower-demo.com", name="Admin", role="admin",
                 password_hash=hash_password(settings.ADMIN_PASSWORD) if settings.ADMIN_PASSWORD else pw_hash)
    cust = User(email="customer@bpower-demo.com", name="Asha Customer", role="customer", password_hash=pw_hash)
    u1 = User(email="techhub@bpower-demo.com", name="Tech Hub Owner", role="vendor", password_hash=pw_hash)
    u2 = User(email="urbanstyle@bpower-demo.com", name="Urban Style Owner", role="vendor", password_hash=pw_hash)
    u3 = User(email="newshop@bpower-demo.com", name="New Shop Owner", role="vendor", password_hash=pw_hash)
    db.add_all([admin, cust, u1, u2, u3])
    db.flush()
    v1 = Vendor(user_id=u1.id, shop_name="Tech Hub", description="Gadgets & accessories", status="approved",
                commission_rate=Decimal("0.10"))
    v2 = Vendor(user_id=u2.id, shop_name="Urban Style", description="Fashion & home", status="approved",
                commission_rate=Decimal("0.15"))
    v3 = Vendor(user_id=u3.id, shop_name="New Shop", description="Awaiting approval", status="pending")
    db.add_all([v1, v2, v3])
    db.flush()
    from .scrapers.mock import img
    rows = [
        (v1, "Electronics", "Wireless Earbuds", "Bluetooth 5.3, 24h battery", "1499", 40),
        (v1, "Electronics", "Power Bank 10000mAh", "Fast charging, dual USB", "999", 25),
        (v1, "Electronics", "Smart Watch", "Heart-rate, SpO2, 7-day battery", "2499", 12),
        (v2, "Fashion", "Cotton T-Shirt", "100% cotton, regular fit", "399", 100),
        (v2, "Home & Kitchen", "Ceramic Mug Set (4)", "350ml microwave-safe", "549", 30),
        (v2, "Home & Kitchen", "LED Desk Lamp", "Dimmable, USB powered", "799", 18),
        (v1, "Books", "Python Programming Handbook", "Beginner to advanced", "649", 50),
    ]
    for v, cat, name, desc, price, stock in rows:
        db.add(Product(vendor_id=v.id, category_id=cats[cat].id, name=name, description=desc, image_url=img(name),
                       price=Decimal(price), inventory=Inventory(quantity=stock)))
    db.commit()


DEMO_CUSTOMERS = ["Priya Sharma", "Rahul Verma", "Sneha Iyer", "Arjun Nair", "Fatima Khan", "Vikram Singh"]


def seed_demo_orders(db: Session, days: int = 30) -> None:
    """Sample customers and orders spread over the last month, for the dashboard. Only when there are no orders.
    Payment references start with DEMO- so the dashboard can say these are samples. Stock is left alone."""
    if db.scalar(select(Order.id).limit(1)):
        return
    products = [p for p in db.scalars(select(Product)) if p.vendor.status == "approved"]
    if not products:
        return
    rng, now = random.Random(7), datetime.now(timezone.utc)
    pw_hash = hash_password(PW)
    buyers = []
    for i, name in enumerate(DEMO_CUSTOMERS):
        email = f"{name.split()[0].lower()}@bpower-demo.com"
        user = db.scalar(select(User).where(User.email == email))
        if not user:
            user = User(email=email, name=name, role="customer", password_hash=pw_hash,
                        created_at=now - timedelta(days=2 + i * 4, hours=i))
            db.add(user)
        buyers.append(user)
    db.flush()
    for n, age in enumerate(sorted((rng.random() ** 1.3 * days for _ in range(70)), reverse=True)):
        when = now - timedelta(days=age)
        if age > 4:
            status = "cancelled" if rng.random() < 0.08 else "delivered"
        else:
            status = rng.choice(["pending", "confirmed", "shipped"] if age < 2 else ["shipped", "delivered"])
        order = Order(customer_id=rng.choice(buyers).id, shipping_address="Sample address, Pune 411001",
                      status=status, total=Decimal(0), created_at=when)
        by_vendor: dict[int, list] = {}
        for p in rng.sample(products, rng.choice([1, 1, 2, 3])):
            by_vendor.setdefault(p.vendor_id, []).append((p, rng.choice([1, 1, 1, 2])))
        for vendor_id, items in by_vendor.items():
            vendor = db.get(Vendor, vendor_id)
            subtotal = money(sum((p.price * q for p, q in items), Decimal(0)))
            vo = VendorOrder(vendor_id=vendor_id, subtotal=subtotal, status=status)
            vo.items = [OrderItem(product_id=p.id, product_name=p.name, unit_price=p.price, quantity=q) for p, q in items]
            fee = money(subtotal * vendor.commission_rate)
            vo.commission = Commission(vendor_id=vendor_id, rate=vendor.commission_rate, amount=fee, vendor_payout=subtotal - fee,
                                       settled_at=when + timedelta(days=7) if status == "delivered" and age > 10 else None)
            order.vendor_orders.append(vo)
            order.total += subtotal
        order.payment = Payment(amount=order.total, method=rng.choice(["cod", "upi", "card"]), status="captured",
                                provider_ref=f"DEMO-{n:04d}", created_at=when)
        db.add(order)
    db.commit()
