from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import current_user
from ..models import User, Vendor
from ..schemas import LoginIn, RegisterIn, TokenOut, UserOut, VendorRegisterIn
from ..security import create_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _token(user: User) -> TokenOut:
    return TokenOut(access_token=create_token(user.id, user.role), user=UserOut.model_validate(user))


def _create(db: Session, body: RegisterIn, role: str) -> User:
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "Email already registered")
    user = User(email=body.email.lower(), name=body.name, role=role, password_hash=hash_password(body.password))
    db.add(user)
    db.flush()
    return user


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    user = _create(db, body, "customer")
    db.commit()
    return _token(user)


@router.post("/register-vendor", response_model=TokenOut, status_code=201)
def register_vendor(body: VendorRegisterIn, db: Session = Depends(get_db)):
    """Vendor accounts start `pending`; an admin must approve before they can list products."""
    if db.scalar(select(Vendor).where(Vendor.shop_name == body.shop_name)):
        raise HTTPException(409, "Shop name already taken")
    user = _create(db, body, "vendor")
    db.add(Vendor(user_id=user.id, shop_name=body.shop_name, description=body.description,
                  commission_rate=settings.DEFAULT_COMMISSION_RATE))
    db.commit()
    return _token(user)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    return _token(user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user
