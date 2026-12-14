"""Demo data: platform list, price comparison catalogue, categories, 2 approved vendors (+1 pending),
7 products, 1 customer, 1 admin. Idempotent."""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Category, Inventory, Platform, Product, User, Vendor
from .scrapers.mock import MockSource
from .security import hash_password
from .services.ingest import run_source

# (name, slug, colour, demo delivery fee in rupees)
PLATFORMS = [("Blinkit", "blinkit", "#f8cb46", 25), ("Zepto", "zepto", "#7b2cbf", 30),
             ("Swiggy Instamart", "instamart", "#fc8019", 20), ("BigBasket Now", "bigbasket", "#6ab04c", 35)]
CATEGORIES = ["Electronics", "Fashion", "Home & Kitchen", "Books", "Grocery"]
PW = "Password@123"


def seed(db: Session) -> None:
    for name, slug, color, fee in PLATFORMS:
        if not db.scalar(select(Platform).where(Platform.slug == slug)):
            db.add(Platform(name=name, slug=slug, color=color, delivery_fee=Decimal(fee)))
    db.commit()
    from .models import CatalogItem
    if not db.scalar(select(CatalogItem).limit(1)):
        run_source(db, MockSource(jitter=False))      # exact sample prices from the brief

    if db.scalar(select(User).limit(1)):
        return
    cats = {n: Category(name=n, slug=n.lower().replace(" & ", "-").replace(" ", "-")) for n in CATEGORIES}
    db.add_all(cats.values())
    pw_hash = hash_password(PW)      # one hash reused: scrypt is deliberately slow
    admin = User(email="admin@bpower-demo.com", name="Admin", role="admin", password_hash=pw_hash)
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
