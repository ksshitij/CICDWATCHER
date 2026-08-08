"""Tests for review-run persistence (start/finish/list/get)."""
import uuid

from app.agents.context import ReviewContext
from app.agents.schemas import ReviewFinding, Severity, SynthesisResult, ApprovalStatus
from app.core.db import init_db
from app.models import ReviewRun
from app.services import runs


async def _make_context(pr_id: str) -> ReviewContext:
    return ReviewContext(
        pr_id=pr_id,
        repo_name="demo/repo",
        commit_sha="abc123",
        diff="@@ -1 +1 @@\n+print('hi')\n",
        title="Test PR",
        created_by=1,
    )


async def test_run_lifecycle():
    await init_db()
    pr_id = uuid.uuid4().hex[:8]
    ctx = await _make_context(pr_id)

    run_id = await runs.start_run(ctx)
    assert run_id is not None

    finding = ReviewFinding(
        file_path="x.py", line_start=1, line_end=1, issue_type="bug",
        severity=Severity.HIGH, title="t", description="d", confidence_score=0.9,
    )
    synthesis = SynthesisResult(
        pr_summary="summary text",
        findings=[finding],
        dropped_findings=2,
        approval_status=ApprovalStatus.AUTO_APPROVED,
    )
    await runs.finish_run(
        pr_id, status="completed", synthesis=synthesis,
        totals=(1000, 0.0123), languages=["Python"],
    )

    listing = await runs.list_runs()
    assert listing["total"] >= 1
    rows = [r for r in listing["runs"] if r["pr_id"] == pr_id]
    assert rows, "run should appear in history"
    row = rows[0]
    assert row["status"] == "completed"
    assert row["findings_count"] == 1
    assert row["total_tokens"] == 1000
    assert row["total_cost_usd"] == 0.0123
    assert row["languages"] == ["Python"]

    detail = await runs.get_run(row["id"])
    assert detail is not None
    assert detail["summary"] == "summary text"
    assert len(detail["findings"]) == 1
    assert detail["findings"][0]["severity"] == "high"


async def test_finish_without_start_is_noop():
    await init_db()
    await runs.finish_run("does-not-exist", status="completed")
    # No exception is the assertion here (best-effort semantics).


async def test_repo_filter():
    await init_db()
    pr_id = uuid.uuid4().hex[:8]
    await runs.start_run(await _make_context(pr_id))
    repo = await runs.list_runs(repo_name="demo/repo")
    assert repo["total"] >= 1
    other = await runs.list_runs(repo_name="nope/nowhere")
    assert other["total"] == 0
