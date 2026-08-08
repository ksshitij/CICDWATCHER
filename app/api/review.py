"""Review-trigger endpoints (manual + simulation) for testing the dashboard.

The GitHub webhook is the production entrypoint; these routes let you drive the
pipeline (and therefore the SSE dashboard) without a live GitHub App — useful
for local development and the jury demo in plan.md §9.
"""
from __future__ import annotations

import logging
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.agents.context import ReviewContext
from app.agents.orchestrator import run_review
from app.agents.schemas import ReviewFinding
from app.core.config import settings
from app.core.guardrails import scrub_secrets_and_pii
from app.core.hitl import Decision, ReviewDecision, review_gate
from app.core.security import require_reviewer, require_user
from app.services.github import GitHubClient

logger = logging.getLogger(__name__)

router = APIRouter(prefix=settings.api_v1_prefix, tags=["review"])


class SimulateRequest(BaseModel):
    """Payload to kick off a simulated review run."""

    pr_id: str | None = Field(default=None, description="Reuse a PR id, or auto-generate.")
    repo_name: str = Field(default="demo/repo")
    commit_sha: str = Field(default="deadbeef")
    title: str = Field(default="Simulated pull request")
    description: str = Field(default="")
    diff: str | None = Field(default=None, description="Unified diff; a sample is used if omitted.")


class SimulateResponse(BaseModel):
    pr_id: str
    stream_url: str


# A small unified diff carrying an obvious SQL-injection risk and a planted
# secret — exercises triage → security routing, scrubbing, and the DAG view.
_SAMPLE_DIFF = """\
diff --git a/db/user_repo.py b/db/user_repo.py
index 1a2b3c4..5d6e7f8 100644
--- a/db/user_repo.py
+++ b/db/user_repo.py
@@ -10,6 +10,12 @@ class UserRepository:
     def __init__(self, conn):
         self.conn = conn

+    def find_by_name(self, name):
+        # AWS_SECRET_ACCESS_KEY = "wJalrXUtnFEMIK7MDENGbPxRfiCYEXAMPLEKEY01"
+        query = "SELECT * FROM users WHERE name = '" + name + "'"
+        cursor = self.conn.execute(query)
+        return cursor.fetchall()
+
     def count(self):
         return self.conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
"""


@router.post(
    "/review/simulate",
    response_model=SimulateResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def simulate_review(
    payload: SimulateRequest,
    background_tasks: BackgroundTasks,
    principal: dict[str, str] = Depends(require_user),
) -> SimulateResponse:
    """Launch a review over a supplied (or sample) diff and return its stream URL."""
    pr_id = payload.pr_id or uuid.uuid4().hex[:8]
    raw_diff = payload.diff if payload.diff is not None else _SAMPLE_DIFF

    context = ReviewContext(
        pr_id=pr_id,
        repo_name=payload.repo_name,
        commit_sha=payload.commit_sha,
        diff=scrub_secrets_and_pii(raw_diff),
        title=scrub_secrets_and_pii(payload.title),
        description=scrub_secrets_and_pii(payload.description),
        created_by=_principal_user_id(principal),
    )
    background_tasks.add_task(run_review, context)

    logger.info("Simulated review dispatched for PR %s", pr_id)
    return SimulateResponse(
        pr_id=pr_id,
        stream_url=f"{settings.api_v1_prefix}/stream/pr/{pr_id}",
    )


class TriggerRequest(BaseModel):
    """Trigger a real review of a GitHub pull request via the API."""

    repo_name: str = Field(..., description="Repository in owner/name form.")
    pr_number: int = Field(..., ge=1)
    dry_run: bool = Field(default=False, description="Do not post comments; print only.")


@router.post("/review/trigger", status_code=status.HTTP_202_ACCEPTED)
async def trigger_review(
    payload: TriggerRequest,
    background_tasks: BackgroundTasks,
    principal: dict[str, str] = Depends(require_user),
) -> dict[str, str]:
    """Fetch a PR from GitHub and run the full pipeline (like the CLI)."""
    if "/" not in payload.repo_name:
        raise HTTPException(status_code=422, detail="repo_name must be 'owner/name'.")
    background_tasks.add_task(
        _run_github_review, payload.repo_name, payload.pr_number, payload.dry_run,
        _principal_user_id(principal),
    )
    return {"status": "accepted", "repo": payload.repo_name, "pr": str(payload.pr_number)}


async def _run_github_review(
    repo_name: str, pr_number: int, dry_run: bool, created_by: int | None
) -> None:
    owner, name = repo_name.split("/", 1)
    async with GitHubClient() as gh:
        raw_diff = await gh.fetch_pr_diff(owner, name, pr_number)
        head_sha = await gh.get_pr_head_sha(owner, name, pr_number)
        ctx = ReviewContext(
            pr_id=str(pr_number),
            repo_name=repo_name,
            commit_sha=head_sha,
            diff=scrub_secrets_and_pii(raw_diff),
            created_by=created_by,
        )
        result = await run_review(ctx)
        if result.findings and not dry_run:
            await gh.post_review(owner, name, pr_number, head_sha, result.findings,
                                 summary=result.pr_summary)
        logger.info(
            "Triggered review %s#%d -> %d findings (dry_run=%s)",
            repo_name, pr_number, len(result.findings), dry_run,
        )


def _principal_user_id(principal: dict[str, str]) -> int | None:
    sub = principal.get("sub", "")
    return int(sub) if sub.isdigit() else None


# ── Human-in-the-Loop approval checkpoint (plan.md §4) ──────────────────

class DecisionRequest(BaseModel):
    """A lead reviewer's ruling on a paused review."""

    decision: Decision
    note: str = Field(default="", description="Optional rationale recorded with the decision.")
    findings: list[ReviewFinding] | None = Field(
        default=None,
        description="Required for 'override': the edited finding set to post instead.",
    )


@router.get("/review/pending", tags=["hitl"])
async def list_pending_reviews(
    principal: dict[str, Any] = Depends(require_reviewer),
) -> dict[str, Any]:
    """List reviews currently paused at the approval checkpoint."""
    return {"pending": review_gate.list_pending()}


@router.get("/review/{pr_id}/pending", tags=["hitl"])
async def get_pending_review(
    pr_id: str,
    principal: dict[str, Any] = Depends(require_reviewer),
) -> dict[str, Any]:
    """Fetch the findings awaiting approval for a specific PR."""
    pending = review_gate.get(pr_id)
    if pending is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No pending review.")
    return pending.summary()


@router.post("/review/{pr_id}/decision", tags=["hitl"])
async def decide_review(
    pr_id: str,
    body: DecisionRequest,
    principal: dict[str, Any] = Depends(require_reviewer),
) -> dict[str, Any]:
    """Approve, reject, or override a paused review, resuming the pipeline."""
    if body.decision is Decision.OVERRIDE and not body.findings:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="'override' requires a 'findings' list to post.",
        )

    ruling = ReviewDecision(
        decision=body.decision,
        reviewer=str(principal.get("sub", "unknown")),
        note=body.note,
        findings_override=body.findings if body.decision is Decision.OVERRIDE else None,
    )
    try:
        review_gate.resolve(pr_id, ruling)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No pending review.")
    except RuntimeError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Already decided.")

    logger.info("Review %s %s by %s", pr_id, body.decision.value, ruling.reviewer)
    return {"pr_id": pr_id, "decision": body.decision.value, "reviewer": ruling.reviewer}


__all__ = ["router"]
