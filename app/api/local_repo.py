"""Local repository watcher API.

Endpoints for inspecting and manually driving the local git watcher:

* ``GET  /api/v1/local/status`` — repository + processing state.
* ``POST /api/v1/local/scan``   — scan now (backfill new commits / force refresh).

The background watcher (see ``app.services.local_repo``) runs continuously when
``LOCAL_REPO_PATH`` is configured; these routes only complement it.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import settings
from app.core.security import require_user
from app.services.local_repo import LocalRepoError, get_watcher

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{settings.api_v1_prefix}/local", tags=["local"])


def _watcher_or_404():
    watcher = get_watcher()
    if watcher is None:
        raise HTTPException(
            status_code=409,
            detail="Local repo watcher is not configured. Set LOCAL_REPO_PATH to a git repository.",
        )
    return watcher


@router.get("/status")
async def local_status(principal: dict = Depends(require_user)) -> dict:
    """Return the watcher configuration and current processing state."""
    watcher = get_watcher()
    if watcher is None:
        return {
            "configured": False,
            "repo_path": None,
            "repo_name": None,
            "available": False,
            "reason": "LOCAL_REPO_PATH not set",
        }
    return watcher.snapshot()


@router.post("/scan")
async def local_scan(principal: dict = Depends(require_user)) -> dict:
    """Scan the watched repository now and dispatch reviews for new commits."""
    watcher = _watcher_or_404()
    if not watcher.available():
        raise HTTPException(
            status_code=422,
            detail=f"Configured path is not a git repository: {watcher.path}",
        )

    from app.agents.orchestrator import run_review

    try:
        dispatched = await watcher.scan_once(run_review)
    except LocalRepoError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {"status": "ok", "dispatched": len(dispatched), "shas": [s[:8] for s in dispatched]}


__all__ = ["router"]
