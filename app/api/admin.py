"""Admin + system health API (RBAC: admin role).

Provides user administration, aggregate statistics, a component health check,
a masked configuration view, and a "doctor" endpoint that validates the current
environment so misconfiguration surfaces early instead of at review time.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.core.db import get_session
from app.core.security import Role, hash_password, require_admin
from app.models import ReviewRun, User

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{settings.api_v1_prefix}", tags=["admin"])

_SENSITIVE_KEYS = ("key", "secret", "password", "token", "private")


class UserCreateRequest(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(..., min_length=8)
    role: Role = Role.DEVELOPER


class UserPatchRequest(BaseModel):
    role: Role | None = None
    is_active: bool | None = None


# ── User administration ────────────────────────────────────────────────


def _user_payload(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }


@router.get("/admin/users")
async def list_users(
    principal: dict[str, Any] = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """List all accounts (admin only)."""
    rows = (await session.execute(select(User).order_by(User.created_at))).scalars().all()
    return {"users": [_user_payload(u) for u in rows]}


@router.post("/admin/users", status_code=status.HTTP_201_CREATED)
async def create_user(
    body: UserCreateRequest,
    principal: dict[str, Any] = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Create an account with an explicit role (admin only)."""
    email = body.email.lower()
    existing = (
        await session.execute(
            select(User).where((User.email == email) | (User.username == body.username))
        )
    ).scalars().first()
    if existing:
        raise HTTPException(status_code=409, detail="Email or username already exists.")

    user = User(
        email=email,
        username=body.username,
        password_hash=hash_password(body.password),
        role=body.role.value,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    logger.info("Admin created user %s (role=%s)", user.email, user.role)
    return _user_payload(user)


@router.patch("/admin/users/{user_id}")
async def patch_user(
    user_id: int,
    body: UserPatchRequest,
    principal: dict[str, Any] = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Update a user's role / active state (admin only)."""
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    demoting_or_disabling = (
        (body.is_active is False)
        or (body.role is not None and body.role != Role.ADMIN)
    )
    if demoting_or_disabling and user.role == Role.ADMIN.value and user.is_active:
        active_admin_count = (
            await session.execute(
                select(func.count(User.id)).where(
                    User.role == Role.ADMIN.value,
                    User.is_active.is_(True),
                )
            )
        ).scalar_one()
        if active_admin_count <= 1:
            raise HTTPException(
                status_code=400,
                detail="Cannot disable or demote the last active admin.",
            )

    if body.role is not None:
        user.role = body.role.value
    if body.is_active is not None:
        user.is_active = body.is_active
    await session.commit()
    logger.info("Admin updated user %s (role=%s, active=%s)", user.email, user.role, user.is_active)
    return _user_payload(user)


# ── Statistics ─────────────────────────────────────────────────────────


@router.get("/admin/stats")
async def stats(
    principal: dict[str, Any] = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Aggregate platform statistics (admin only)."""
    user_count = (await session.execute(select(func.count(User.id)))).scalar_one()
    run_count = (await session.execute(select(func.count(ReviewRun.id)))).scalar_one()
    findings_total = (
        await session.execute(select(func.coalesce(func.sum(ReviewRun.findings_count), 0)))
    ).scalar_one()
    tokens_total = (
        await session.execute(select(func.coalesce(func.sum(ReviewRun.total_tokens), 0)))
    ).scalar_one()
    cost_total = (
        await session.execute(select(func.coalesce(func.sum(ReviewRun.total_cost_usd), 0.0)))
    ).scalar_one()

    recent = (
        await session.execute(select(ReviewRun).order_by(ReviewRun.started_at.desc()).limit(5))
    ).scalars().all()

    return {
        "users": user_count,
        "runs": run_count,
        "findings": int(findings_total),
        "tokens": int(tokens_total),
        "cost_usd": round(float(cost_total), 6),
        "recent_runs": [
            {
                "id": r.id,
                "pr_id": r.pr_id,
                "repo_name": r.repo_name,
                "status": r.status,
                "findings_count": r.findings_count,
                "total_cost_usd": r.total_cost_usd,
                "started_at": r.started_at.isoformat() if r.started_at else None,
            }
            for r in recent
        ],
    }


# ── System health / configuration ──────────────────────────────────────


@router.get("/system/health")
async def system_health() -> dict[str, Any]:
    """Component-level health probe (no auth — used by load balancers/UIs)."""
    from app.core.db import get_engine
    from app.services import rag

    db_ok = True
    try:
        import sqlalchemy
        engine = get_engine()
        async with engine.connect() as conn:
            await conn.execute(sqlalchemy.text("SELECT 1"))
    except Exception:
        db_ok = False

    llm_configured = bool(settings.llm_api_key)
    vector_ok = True
    try:
        rag.count()
    except Exception:
        vector_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "components": {
            "database": "ok" if db_ok else "error",
            "llm_gateway": "configured" if llm_configured else ("mock" if settings.mock_llm else "not_configured"),
            "vector_store": "ok" if vector_ok else "unavailable",
            "auth": {
                "enabled": settings.auth_enabled,
                "scheme": "RS256" if settings.jwt_public_key else ("HS256" if settings.jwt_secret else "none"),
            },
        },
        "environment": settings.environment,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/system/config")
async def system_config(
    principal: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    """Masked view of the active configuration (admin only)."""
    raw = settings.model_dump()
    masked: dict[str, Any] = {}
    for key, value in raw.items():
        if any(s in key.lower() for s in _SENSITIVE_KEYS) and value:
            masked[key] = "***" if isinstance(value, str) and value else value
        else:
            masked[key] = value
    return {"config": masked}


@router.post("/system/doctor")
async def system_doctor(
    principal: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    """Validate the deployment configuration and report actionable issues."""
    issues: list[dict[str, str]] = []
    checks: list[dict[str, Any]] = []

    if not settings.llm_api_key:
        issues.append({"field": "LLM_API_KEY", "hint": "No gateway key set. Reviews will fail "
                        "unless MOCK_LLM=true (offline demo mode)."})
    if settings.auth_enabled and not (settings.jwt_secret or settings.jwt_public_key):
        issues.append({"field": "AUTH_ENABLED", "hint": "Auth is enabled but no JWT secret or "
                        "RSA public key is configured."})
    if settings.github_webhook_secret and len(settings.github_webhook_secret) < 16:
        issues.append({"field": "GITHUB_WEBHOOK_SECRET", "hint": "Webhook secret looks weak "
                        "(< 16 chars)."})

    db_ok = True
    try:
        from app.core.db import init_db
        db_ok = await init_db()
    except Exception:
        db_ok = False
    checks.append({"component": "database", "ok": db_ok})

    llm_ok = bool(settings.llm_api_key) or settings.mock_llm
    checks.append({"component": "llm_gateway", "ok": llm_ok,
                   "mode": "mock" if settings.mock_llm else ("configured" if settings.llm_api_key else "missing")})

    return {
        "healthy": not issues,
        "mock_mode": settings.mock_llm,
        "checks": checks,
        "issues": issues,
    }


__all__ = ["router"]
