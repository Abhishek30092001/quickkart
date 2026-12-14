"""Database schema.

Two bounded areas share one database:

  A. Price comparison : platforms -> product_prices <- catalog_items  (+ price_history)
  B. Marketplace      : users, vendors, categories, products, inventory,
                        orders -> vendor_orders -> order_items, payments, commissions

Money uses Numeric(12,2) (exact decimals) – never float.
"""
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (Boolean, Date, DateTime, Enum, Float, ForeignKey, Integer, Numeric, String, Text,
                        UniqueConstraint, Index)
from sqlalchemy.types import TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class UTCDateTime(TypeDecorator):
    """Always timezone-aware UTC in Python. SQLite drops tzinfo; this puts it back so the API emits '...+00:00'."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and value.tzinfo is not None:
            value = value.astimezone(timezone.utc)
        return value

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=timezone.utc) if value is not None and value.tzinfo is None else value


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


Money = Numeric(12, 2)

ROLES = ("customer", "vendor", "admin")
VENDOR_STATUSES = ("pending", "approved", "rejected")
ORDER_STATUSES = ("pending", "confirmed", "shipped", "delivered", "cancelled")


# --------------------------------------------------------------------------- marketplace
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(Enum(*ROLES, name="role"), default="customer")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    vendor: Mapped["Vendor | None"] = relationship(back_populates="user", uselist=False)


class Vendor(Base):
    __tablename__ = "vendors"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    shop_name: Mapped[str] = mapped_column(String(160), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(Enum(*VENDOR_STATUSES, name="vendor_status"), default="pending")
    commission_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4), default=Decimal("0.10"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    user: Mapped[User] = relationship(back_populates="vendor")
    products: Mapped[list["Product"]] = relationship(back_populates="vendor")


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True)


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id"), index=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    image_url: Mapped[str] = mapped_column(String(500), default="")
    price: Mapped[Decimal] = mapped_column(Money)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    vendor: Mapped[Vendor] = relationship(back_populates="products")
    category: Mapped[Category | None] = relationship()
    inventory: Mapped["Inventory"] = relationship(back_populates="product", uselist=False,
                                                  cascade="all, delete-orphan")


class Inventory(Base):
    """Stock is a separate table so it can later be row-locked / moved to a warehouse model."""
    __tablename__ = "inventory"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)

    product: Mapped[Product] = relationship(back_populates="inventory")


class Order(Base):
    """What the customer sees: one checkout = one Order, split into one VendorOrder per vendor."""
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(Enum(*ORDER_STATUSES, name="order_status"), default="pending")
    total: Mapped[Decimal] = mapped_column(Money)
    shipping_address: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    customer: Mapped[User] = relationship()
    vendor_orders: Mapped[list["VendorOrder"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    payment: Mapped["Payment | None"] = relationship(back_populates="order", uselist=False)


class VendorOrder(Base):
    """Vendor-wise split of an order. The vendor only ever sees / updates these."""
    __tablename__ = "vendor_orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id"), index=True)
    status: Mapped[str] = mapped_column(Enum(*ORDER_STATUSES, name="vendor_order_status"), default="pending")
    subtotal: Mapped[Decimal] = mapped_column(Money)

    order: Mapped[Order] = relationship(back_populates="vendor_orders")
    vendor: Mapped[Vendor] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(back_populates="vendor_order", cascade="all, delete-orphan")
    commission: Mapped["Commission | None"] = relationship(back_populates="vendor_order", uselist=False)


class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    vendor_order_id: Mapped[int] = mapped_column(ForeignKey("vendor_orders.id"), index=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    product_name: Mapped[str] = mapped_column(String(200))   # snapshot: product may be edited/deleted later
    unit_price: Mapped[Decimal] = mapped_column(Money)         # snapshot of price at purchase time
    quantity: Mapped[int] = mapped_column(Integer)

    vendor_order: Mapped[VendorOrder] = relationship(back_populates="items")


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), unique=True)
    amount: Mapped[Decimal] = mapped_column(Money)
    method: Mapped[str] = mapped_column(String(30), default="cod")
    status: Mapped[str] = mapped_column(String(20), default="captured")  # gateway integration point
    provider_ref: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    order: Mapped[Order] = relationship(back_populates="payment")


class Commission(Base):
    """Platform fee on a vendor order + what the vendor is owed. settled_at marks payout."""
    __tablename__ = "commissions"
    id: Mapped[int] = mapped_column(primary_key=True)
    vendor_order_id: Mapped[int] = mapped_column(ForeignKey("vendor_orders.id"), unique=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id"), index=True)
    rate: Mapped[Decimal] = mapped_column(Numeric(5, 4))
    amount: Mapped[Decimal] = mapped_column(Money)            # platform's cut
    vendor_payout: Mapped[Decimal] = mapped_column(Money)     # subtotal - amount
    settled_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    vendor_order: Mapped[VendorOrder] = relationship(back_populates="commission")


# --------------------------------------------------------------------------- price comparison
class Platform(Base):
    __tablename__ = "platforms"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    color: Mapped[str] = mapped_column(String(9), default="#888888")
    delivery_fee: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))


class CatalogItem(Base):
    """Canonical product that offers from different platforms are matched onto."""
    __tablename__ = "catalog_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    match_key: Mapped[str] = mapped_column(String(200), unique=True, index=True)  # brand|name|size
    name: Mapped[str] = mapped_column(String(200), index=True)
    brand: Mapped[str] = mapped_column(String(100), default="")
    size_value: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)  # in g / ml / pc
    size_unit: Mapped[str] = mapped_column(String(10), default="")
    category: Mapped[str] = mapped_column(String(80), default="")
    image_url: Mapped[str] = mapped_column(String(500), default="")

    prices: Mapped[list["ProductPrice"]] = relationship(back_populates="item", cascade="all, delete-orphan")


class ProductPrice(Base):
    """Latest offer of a catalog item on a platform (one row per item+platform)."""
    __tablename__ = "product_prices"
    __table_args__ = (UniqueConstraint("catalog_item_id", "platform_id"),
                      Index("ix_price_item_price", "catalog_item_id", "price"))
    id: Mapped[int] = mapped_column(primary_key=True)
    catalog_item_id: Mapped[int] = mapped_column(ForeignKey("catalog_items.id"))
    platform_id: Mapped[int] = mapped_column(ForeignKey("platforms.id"))
    platform_title: Mapped[str] = mapped_column(String(250), default="")  # raw title as listed
    price: Mapped[Decimal] = mapped_column(Money)
    mrp: Mapped[Decimal | None] = mapped_column(Money, nullable=True)
    in_stock: Mapped[bool] = mapped_column(Boolean, default=True)
    delivery_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_url: Mapped[str] = mapped_column(String(500), default="")
    last_updated: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    item: Mapped[CatalogItem] = relationship(back_populates="prices")
    platform: Mapped[Platform] = relationship()


class PriceHistory(Base):
    """Append-only; written only when a price/stock actually changes."""
    __tablename__ = "price_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    catalog_item_id: Mapped[int] = mapped_column(ForeignKey("catalog_items.id"), index=True)
    platform_id: Mapped[int] = mapped_column(ForeignKey("platforms.id"))
    price: Mapped[Decimal] = mapped_column(Money)
    in_stock: Mapped[bool] = mapped_column(Boolean, default=True)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class IngestRun(Base):
    """Audit row per scheduled refresh: what ran, how it went."""
    __tablename__ = "ingest_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(40))
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    records: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str] = mapped_column(Text, default="")


class ObservedPrice(Base):
    """A real price somebody recorded (Open Prices). Kept apart from product_prices so it never mixes with demo data."""
    __tablename__ = "observed_prices"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)       # id at the source
    product_code: Mapped[str] = mapped_column(String(64), index=True)             # barcode: same code = same product
    title: Mapped[str] = mapped_column(String(255))
    brand: Mapped[str] = mapped_column(String(120), default="")
    category: Mapped[str] = mapped_column(String(80), default="")
    quantity: Mapped[str] = mapped_column(String(40), default="")
    image_url: Mapped[str] = mapped_column(String(500), default="")
    platform: Mapped[str] = mapped_column(String(30), index=True)                 # blinkit | zepto | ... | store
    store: Mapped[str] = mapped_column(String(200), default="")
    city: Mapped[str] = mapped_column(String(120), default="", index=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    price: Mapped[Decimal] = mapped_column(Money)
    mrp: Mapped[Decimal | None] = mapped_column(Money, nullable=True)
    observed_on: Mapped[date] = mapped_column(Date)
    source_url: Mapped[str] = mapped_column(String(300), default="")
