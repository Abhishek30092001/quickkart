"""FastAPI dependencies: current user + role-based access control."""
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWTError
from sqlalchemy.orm import Session

from .db import get_db
from .models import User, Vendor
from .security import decode_token

bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise HTTPException(401, "Not authenticated")
    try:
        payload = decode_token(creds.credentials)
    except PyJWTError:
        raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(401, "User no longer exists")
    return user


def require_role(*roles: str):
    def checker(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, f"Requires role: {', '.join(roles)}")
        return user
    return checker


def approved_vendor(user: User = Depends(require_role("vendor")), db: Session = Depends(get_db)) -> Vendor:
    vendor = user.vendor
    if vendor is None:
        raise HTTPException(403, "No vendor profile")
    if vendor.status != "approved":
        raise HTTPException(403, f"Vendor account is {vendor.status}; an admin must approve it first")
    return vendor
