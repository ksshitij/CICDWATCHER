"""Authentication API: signup, login, refresh, logout, profile.

Tokens:
* **Access token** — short-lived JWT (RS256 PEM or HS256 ``JWT_SECRET``).
* **Refresh token** — opaque, rotating, stored hashed in the DB; exchanged for
  a new access token on expiry. Revoked on rotation and logout.

Signup is open when ``REGISTRATION_ENABLED=true``. The first registered user is
bootstrapped as an **admin** (so a fresh deploy has an owner immediately).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import or_, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.core.db import get_session
from app.core.security import (
    Role,
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    require_user,
    verify_password,
)
from app.models import RefreshToken, User, utcnow

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{settings.api_v1_prefix}/auth", tags=["auth"])

# A valid bcrypt hash we never match against a real account. When an identity
# is unknown we still run one bcrypt check against this, so unknown-user and
# wrong-password attempts take the same time (defeats timing-based enumeration).
_DUMMY_PASSWORD_HASH = "$2b$12$pxqzHomxeSmjyj90BT7YrexGZqT8RpAMEjcad81rr.zqzzcvOuuAa"


# ── Request / response contracts ───────────────────────────────────────


class SignupRequest(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(..., min_length=1)  # min-length enforced with a friendly message


class LoginRequest(BaseModel):
    identity: str = Field(..., description="Email or username.")
    password: str = Field(..., min_length=1)


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=1)


class UserOut(BaseModel):
    id: int
    email: str
    username: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


def _user_payload(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        username=user.username,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


async def _store_refresh(session: AsyncSession, user_id: int, raw_token: str, user_agent: str) -> None:
    session.add(
        RefreshToken(
            user_id=user_id,
            token_hash=hash_refresh_token(raw_token),
            expires_at=utcnow() + timedelta(seconds=settings.refresh_token_ttl_seconds),
            user_agent=user_agent[:200],
        )
    )
    await session.commit()


async def _issue_tokens(session: AsyncSession, user: User, user_agent: str) -> TokenResponse:
    access = create_access_token(str(user.id), Role(user.role))
    raw_refresh = generate_refresh_token()
    await _store_refresh(session, user.id, raw_refresh, user_agent)
    return TokenResponse(
        access_token=access,
        refresh_token=raw_refresh,
        expires_in=settings.jwt_access_token_ttl_seconds,
        user=_user_payload(user),
    )


async def _get_user_by_identity(session: AsyncSession, identity: str) -> User | None:
    stmt = select(User).where(
        or_(User.email == identity.lower(), User.username == identity)
    )
    return (await session.execute(stmt)).scalars().first()


# ── Endpoints ──────────────────────────────────────────────────────────


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(body: SignupRequest, request: Request, session: AsyncSession = Depends(get_session)) -> TokenResponse:
    """Register a new account and log it in immediately."""
    if not settings.registration_enabled:
        raise HTTPException(status_code=403, detail="Registration is disabled.")

    if len(body.password) < settings.password_min_length:
        raise HTTPException(
            status_code=422,
            detail=f"Password must be at least {settings.password_min_length} characters.",
        )

    email = body.email.lower()
    existing = await _get_user_by_identity(session, email)
    if existing is not None and existing.email == email:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    username_exists = (
        await session.execute(select(User).where(User.username == body.username))
    ).scalars().first()
    if username_exists:
        raise HTTPException(status_code=409, detail="This username is already taken.")

    # First account on a fresh deploy becomes the admin.
    count = (await session.execute(select(User.id))).all()
    role = Role.ADMIN.value if len(count) == 0 else Role.DEVELOPER.value

    user = User(
        email=email,
        username=body.username,
        password_hash=hash_password(body.password),
        role=role,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)

    logger.info("New account registered: %s (role=%s)", user.email, user.role)
    user_agent = request.headers.get("user-agent", "")
    return await _issue_tokens(session, user, user_agent)


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, request: Request, session: AsyncSession = Depends(get_session)) -> TokenResponse:
    """Log in with email or username + password."""
    user = await _get_user_by_identity(session, body.identity.strip())
    if user is None:
        # Burn the same time as a real bcrypt check so unknown vs. wrong-password
        # attempts are indistinguishable.
        verify_password(body.password, _DUMMY_PASSWORD_HASH)
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    if not user.is_active:
        # Uniform message: never reveal that an account exists but is disabled.
        raise HTTPException(status_code=401, detail="Invalid credentials.")

    user.last_login_at = utcnow()
    await session.commit()
    logger.info("User logged in: %s", user.email)
    user_agent = request.headers.get("user-agent", "")
    return await _issue_tokens(session, user, user_agent)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, request: Request, session: AsyncSession = Depends(get_session)) -> TokenResponse:
    """Exchange a valid refresh token for a new token pair (rotation)."""
    token_hash = hash_refresh_token(body.refresh_token)
    stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    stored = (await session.execute(stmt)).scalars().first()

    if stored is None or stored.revoked or stored.expires_at < utcnow():
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")

    user = await session.get(User, stored.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Account unavailable.")

    # Rotate: revoke the old token, mint a fresh pair.
    stored.revoked = True
    await session.commit()
    logger.info("Refresh token rotated for user %s", user.email)
    user_agent = request.headers.get("user-agent", "")
    return await _issue_tokens(session, user, user_agent)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(body: LogoutRequest, session: AsyncSession = Depends(get_session)) -> Response:
    """Revoke a refresh token (client discards its access token)."""
    token_hash = hash_refresh_token(body.refresh_token)
    stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    stored = (await session.execute(stmt)).scalars().first()
    if stored is not None and not stored.revoked:
        stored.revoked = True
        await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserOut)
async def me(
    principal: dict[str, Any] = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    """Return the authenticated user's profile."""
    user = await session.get(User, int(principal["sub"]))
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return _user_payload(user)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    body: ChangePasswordRequest,
    principal: dict[str, Any] = Depends(require_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Change the authenticated user's password."""
    user = await session.get(User, int(principal["sub"]))
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="Current password is incorrect.")
    if len(body.new_password) < settings.password_min_length:
        raise HTTPException(
            status_code=422,
            detail=f"Password must be at least {settings.password_min_length} characters.",
        )
    user.password_hash = hash_password(body.new_password)
    await session.commit()
    logger.info("Password changed for user %s", user.email)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["router"]
