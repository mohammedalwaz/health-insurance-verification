"""Backend-managed Demo Authentication (PBKDF2 password hashing + PyJWT + RBAC)."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
import jwt
from fastapi import Depends, Header, HTTPException, status
from pydantic import BaseModel
from .config import get_settings
from .database import DatabaseService

DEMO_ADMIN_ID = "00000000-0000-0000-0000-000000000000"


class AuthenticatedUser(BaseModel):
    """Verified user identity and authoritative role."""

    id: str
    email: str
    full_name: str
    role: str
    is_active: bool


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"


def verify_password(password: str, stored_hash: Optional[str]) -> bool:
    """Verify a plain-text password against a stored PBKDF2-HMAC-SHA256 hash."""
    if not stored_hash or not stored_hash.startswith("pbkdf2_sha256$"):
        return False
    parts = stored_hash.split("$")
    if len(parts) != 3:
        return False
    _, salt, expected_hex = parts
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return hmac.compare_digest(digest.hex(), expected_hex)


def create_access_token(user_id: str, email: str, role: str) -> str:
    """Generate a signed HS256 JWT token on the backend."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "iat": now,
        "exp": now + timedelta(hours=settings.jwt_expire_hours),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def get_current_user(authorization: Optional[str] = Header(default=None)) -> AuthenticatedUser:
    """Verify backend-issued Bearer JWT and load authoritative user/admin identity."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization token.",
        )

    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session token. Please log in again.",
        ) from exc

    sub = payload.get("sub")
    token_email = (payload.get("email") or "").lower()

    # Fixed demo administrator check (verified against backend env config, never frontend role)
    if sub == DEMO_ADMIN_ID and token_email == settings.demo_admin_email.lower():
        return AuthenticatedUser(
            id=DEMO_ADMIN_ID,
            email=settings.demo_admin_email,
            full_name=settings.demo_admin_name,
            role="admin",
            is_active=True,
        )

    # Normal user (or DB-promoted admin) lookup in public.user_profiles
    db = DatabaseService()
    profile = db.get_user_profile(str(sub))
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found. Please log in again.",
        )
    if not profile.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated by an administrator.",
        )

    return AuthenticatedUser(
        id=str(profile["id"]),
        email=profile["email"],
        full_name=profile["full_name"],
        role=profile["role"],
        is_active=bool(profile["is_active"]),
    )


def require_admin(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    """Enforce administrator role strictly on the backend."""
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return user
