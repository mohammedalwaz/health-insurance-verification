"""Supabase JWT authentication and Role-Based Access Control (RBAC) dependencies."""

from typing import Optional
from fastapi import Depends, Header, HTTPException, status
from pydantic import BaseModel
from supabase import Client, create_client
from .config import get_settings


class AuthenticatedUser(BaseModel):
    """Verified user identity and authoritative role loaded from Supabase."""

    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    access_token: str


def _create_anon_client() -> Client:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase credentials are not configured on the backend.",
        )
    return create_client(settings.supabase_url, settings.supabase_key)


def get_current_user(authorization: Optional[str] = Header(default=None)) -> AuthenticatedUser:
    """Verify Supabase Bearer JWT and load authoritative role from public.user_profiles."""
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

    client = _create_anon_client()
    try:
        user_resp = client.auth.get_user(token)
        auth_user = getattr(user_resp, "user", None)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session. Please log in again.",
        ) from exc

    if not auth_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User session could not be verified.",
        )

    # Authenticate PostgREST with the user's own JWT so RLS applies cleanly
    client.postgrest.auth(token)
    profile_res = (
        client.table("user_profiles")
        .select("id, full_name, email, role, is_active")
        .eq("id", str(auth_user.id))
        .limit(1)
        .execute()
    )

    if not profile_res.data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User profile not found in database.",
        )

    profile = profile_res.data[0]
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
        access_token=token,
    )


def require_admin(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    """Enforce administrator role strictly on the backend."""
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return user
