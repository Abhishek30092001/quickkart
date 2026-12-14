from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, PlainSerializer, field_validator

Money = Annotated[Decimal, PlainSerializer(lambda d: float(d), return_type=float, when_used="json")]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth
class RegisterIn(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class VendorRegisterIn(RegisterIn):
    shop_name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(ORM):
    id: int
    email: str
    name: str
    role: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---- marketplace
class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class CategoryOut(ORM):
    id: int
    name: str
    slug: str


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    image_url: str = Field(default="", max_length=500)
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    stock: int = Field(ge=0, le=1_000_000)
    category_id: int | None = None

    @field_validator("image_url")
    @classmethod
    def _url(cls, v: str) -> str:
        if v and not v.startswith(("http://", "https://", "/")):
            raise ValueError("image_url must be http(s) or a site-relative path")
        return v


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    image_url: str | None = Field(default=None, max_length=500)
    price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    stock: int | None = Field(default=None, ge=0, le=1_000_000)
    category_id: int | None = None
    is_active: bool | None = None


class ProductOut(BaseModel):
    id: int
    name: str
    description: str
    image_url: str
    price: Money
    stock: int
    is_active: bool
    category_id: int | None
    category: str | None
    vendor_id: int
    vendor: str


class CartLine(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=100)


class CheckoutIn(BaseModel):
    items: list[CartLine] = Field(min_length=1, max_length=100)
    shipping_address: str = Field(min_length=5, max_length=500)
    payment_method: Literal["cod", "card", "upi"] = "cod"


class OrderItemOut(ORM):
    product_id: int | None
    product_name: str
    unit_price: Money
    quantity: int


class VendorOrderOut(BaseModel):
    id: int
    order_id: int
    vendor_id: int
    vendor: str
    status: str
    subtotal: Money
    items: list[OrderItemOut]
    commission: Money | None = None
    vendor_payout: Money | None = None
    settled: bool | None = None
    customer: str | None = None
    shipping_address: str | None = None


class OrderOut(BaseModel):
    id: int
    status: str
    total: Money
    shipping_address: str
    created_at: datetime
    payment_method: str | None
    payment_status: str | None
    customer: str | None = None
    parts: list[VendorOrderOut]


class StatusIn(BaseModel):
    status: Literal["confirmed", "shipped", "delivered", "cancelled"]


# ---- admin
class VendorOut(BaseModel):
    id: int
    shop_name: str
    description: str
    status: str
    commission_rate: float
    owner_email: str
    owner_name: str
    product_count: int


class VendorReview(BaseModel):
    status: Literal["approved", "rejected", "pending"] | None = None
    commission_rate: Decimal | None = Field(default=None, ge=0, le=Decimal("0.5"), max_digits=5, decimal_places=4)
