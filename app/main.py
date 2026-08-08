"""FastAPI application entrypoint.

Exposes:
* ``GET  /``               — liveness/health probe.
* ``GET  /api/v1/health``  — readiness probe with build metadata.
* ``POST /api/v1/webhook/github`` — GitHub webhook receiver. Verifies the HMAC
  signature, scrubs secrets/PII from the payload, and dispatches the review to
  an async background task so the webhook returns within GitHub's timeout.
* ``/api/v1/auth/*``       — signup / login / refresh / logout / profile.
* ``/api/v1/history/*``    — persisted review-run history.
* ``/api/v1/admin/*``      — admin: user management, stats, system health/config.
* ``/api/v1/review/*``     — manual / simulated review triggers + HITL decisions.
* ``/api/v1/knowledge/*``  — RAG knowledge-base management.
* ``/api/v1/stream/*``     — SSE event stream for the live dashboard.

The startup lifespan initializes the database (best-effort), so the server and
reviews keep working even when persistence is unavailable.
"""
from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, Header, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from app.agents.context import ReviewContext
from app.agents.orchestrator import run_review
from app.api import admin as admin_routes
from app.api import auth as auth_routes
from app.api import history as history_routes
from app.api import knowledge as knowledge_routes
from app.api import local_repo as local_repo_routes
from app.api import review as review_routes
from app.api import stream as stream_routes
from app.core.config import settings
from app.core.db import init_db
from app.core.guardrails import scrub_secrets_and_pii
from app.core.logging import setup_logging
from app.core.middleware import (
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.observability import flush_traces
from app.core.ratelimit import RateLimitMiddleware
from app.core.security import verify_github_signature
from app.core.tls import configure_tls
from app.services.github import GitHubClient
from app.services.local_repo import LocalRepoError, get_watcher

_STATIC_DIR = Path(__file__).parent / "static"

# Configure TLS trust (OS store / CA bundle) before any outbound HTTPS.
configure_tls()

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Start persistence (best-effort) and expose misconfig early.
    await init_db()

    # Start the local repository watcher (no-op when LOCAL_REPO_PATH is unset).
    watcher_task = _start_watcher()

    yield

    if watcher_task is not None:
        watcher_task.cancel()
        try:
            await watcher_task
        except asyncio.CancelledError:
            pass
    flush_traces()


def _start_watcher() -> asyncio.Task | None:
    """Launch the background watcher task if a local repo is configured."""
    watcher = get_watcher()
    if watcher is None:
        logger.info("Local repo watcher disabled (LOCAL_REPO_PATH not set).")
        return None
    if not watcher.available():
        logger.warning("Local repo watcher configured but %s is not a git repo.", watcher.path)
        return None
    return asyncio.create_task(_watcher_loop(watcher))


async def _watcher_loop(watcher) -> None:
    """Poll the watched repo; backfill initial commits, then review new ones."""
    from app.agents.orchestrator import run_review

    try:
        await watcher.scan_once(run_review, initial=True)
    except LocalRepoError:
        logger.exception("Initial local repo scan failed")
    while True:
        await asyncio.sleep(max(1.0, settings.local_repo_poll_seconds))
        try:
            await watcher.scan_once(run_review)
        except LocalRepoError:
            logger.warning("Local repo unavailable; will retry.", exc_info=True)
        except Exception:
            logger.exception("Local repo watcher iteration failed")


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="AI-Powered Multi-Agent Code Review & Suggestion System.",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Allow the Next.js dashboard (separate origin) to call the API + SSE stream.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security + observability middleware (outer → inner order matters).
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, global_limit=settings.rate_limit_global,
                   auth_limit=settings.rate_limit_auth, enabled=settings.rate_limit_enabled)
app.add_middleware(RequestContextMiddleware)

# Routers: auth, history, admin/system, SSE, review, knowledge, local watcher.
app.include_router(auth_routes.router)
app.include_router(history_routes.router)
app.include_router(admin_routes.router)
app.include_router(stream_routes.router)
app.include_router(review_routes.router)
app.include_router(knowledge_routes.router)
app.include_router(local_repo_routes.router)

# Events GitHub sends that should trigger a review.
_REVIEWABLE_ACTIONS = {"opened", "synchronize", "reopened", "ready_for_review"}


@app.get("/dashboard", tags=["dashboard"], include_in_schema=False)
async def dashboard() -> FileResponse:
    """Serve the real-time agent dashboard (plan.md §4)."""
    return FileResponse(_STATIC_DIR / "dashboard.html", media_type="text/html")


@app.get("/", tags=["health"])
async def root() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "ok", "service": settings.app_name}


@app.get(f"{settings.api_v1_prefix}/health", tags=["health"])
async def health() -> dict[str, str]:
    """Readiness probe with environment metadata."""
    return {
        "status": "ok",
        "environment": settings.environment,
        "version": app.version,
    }


@app.post(f"{settings.api_v1_prefix}/webhook/github", tags=["webhook"])
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_github_event: str = Header(default=""),
    x_hub_signature_256: str | None = Header(default=None),
) -> JSONResponse:
    """Receive a GitHub webhook, verify it, scrub it, and dispatch a review."""
    # 1. Integrity: constant-time HMAC-SHA256 verification over the raw body.
    raw_body = await verify_github_signature(request, x_hub_signature_256)

    if x_github_event != "pull_request":
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content={"status": "ignored", "reason": f"event '{x_github_event}' not handled"},
        )

    payload = json.loads(raw_body.decode("utf-8"))
    action = payload.get("action", "")
    if action not in _REVIEWABLE_ACTIONS:
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content={"status": "ignored", "reason": f"action '{action}' not reviewable"},
        )

    pr = payload["pull_request"]
    repo = payload["repository"]
    owner, name = repo["owner"]["login"], repo["name"]
    pr_number = pr["number"]

    # 2. Sanitize untrusted, LLM-facing text fields before anything else touches them.
    ctx = ReviewContext(
        pr_id=str(pr_number),
        repo_name=repo["full_name"],
        commit_sha=pr["head"]["sha"],
        diff="",  # populated by the background worker after fetching + scrubbing
        author=pr["user"]["login"],
        title=scrub_secrets_and_pii(pr.get("title") or ""),
        description=scrub_secrets_and_pii(pr.get("body") or ""),
    )

    # 3. Offload the heavy work so the webhook returns fast (GitHub 10s budget).
    background_tasks.add_task(_process_review, owner, name, pr_number, ctx)

    logger.info("Accepted review for %s#%d (action=%s)", repo["full_name"], pr_number, action)
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={"status": "accepted", "pr": pr_number, "repo": repo["full_name"]},
    )


async def _process_review(owner: str, name: str, pr_number: int, ctx: ReviewContext) -> None:
    """Background worker: fetch diff, scrub, run agents, post results."""
    try:
        async with GitHubClient() as gh:
            raw_diff = await gh.fetch_pr_diff(owner, name, pr_number)
            ctx.diff = scrub_secrets_and_pii(raw_diff)

            result = await run_review(ctx)

            if result.findings:
                await gh.post_review(
                    owner,
                    name,
                    pr_number,
                    ctx.commit_sha,
                    result.findings,
                    summary=result.pr_summary,
                )
        logger.info(
            "Review complete for %s#%d: %d findings, %d dropped",
            ctx.repo_name,
            pr_number,
            len(result.findings),
            result.dropped_findings,
        )
    except Exception:  # Background tasks have no client to surface errors to.
        logger.exception("Review failed for %s#%d", ctx.repo_name, pr_number)
    finally:
        flush_traces()


__all__ = ["app"]
