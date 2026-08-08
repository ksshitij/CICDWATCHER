"""Review history API (read-only, any authenticated user).

Lets the dashboard show past runs, their findings, languages, and cost.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.config import settings
from app.core.security import require_user
from app.services import runs

router = APIRouter(prefix=f"{settings.api_v1_prefix}/history", tags=["history"])


@router.get("")
async def list_review_runs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    repo: str | None = Query(None, description="Filter by repository (owner/name)."),
    principal: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    """Return a paginated list of past review runs (newest first)."""
    return await runs.list_runs(page=page, page_size=page_size, repo_name=repo)


@router.get("/repo/{repo_name}")
async def list_repo_runs(
    repo_name: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    principal: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    """Return the review history for a specific repository."""
    return await runs.list_runs(page=page, page_size=page_size, repo_name=repo_name)


@router.get("/{run_id}")
async def get_review_run(
    run_id: int,
    principal: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    """Return a single run, including its final findings snapshot."""
    data = await runs.get_run(run_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Review run not found.")
    return data


__all__ = ["router"]
