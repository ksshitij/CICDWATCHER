"""End-to-end orchestrator test in offline (mock) mode — the whole pipeline
without any API key, exercising agents → synthesizer → persistence."""
import uuid

import pytest

from app.agents.context import ReviewContext
from app.agents.orchestrator import run_review
from app.agents.schemas import ApprovalStatus
from app.core.config import settings
from app.core.db import init_db
from app.services import runs

_SQLI_DIFF = """\
diff --git a/db/user_repo.py b/db/user_repo.py
index 111..222 100644
--- a/db/user_repo.py
+++ b/db/user_repo.py
@@ -10,6 +10,8 @@ def get_user(user_id):
     return None
 
+def lookup(user_id):
+    query = "SELECT * FROM users WHERE id = " + user_id
+    return db.execute(query)
+
+    api_key = "AKIAIOSFODNN7EXAMPLE"
"""


@pytest.fixture
def mock_mode():
    prev = settings.mock_llm
    prev_hitl = settings.hitl_enabled
    settings.mock_llm = True
    settings.hitl_enabled = False
    yield
    settings.mock_llm = prev
    settings.hitl_enabled = prev_hitl


async def test_full_pipeline_offline(mock_mode):
    await init_db()
    pr_id = uuid.uuid4().hex[:8]
    ctx = ReviewContext(
        pr_id=pr_id,
        repo_name="demo/repo",
        commit_sha="deadbeef",
        diff=_SQLI_DIFF,
        title="Offline end-to-end",
    )

    result = await run_review(ctx)

    # Agents ran and produced anchored findings.
    assert result.findings, "mock pipeline should surface findings"
    assert any(f.issue_type.value == "security" for f in result.findings)
    assert result.approval_status in (ApprovalStatus.AUTO_APPROVED, ApprovalStatus.PENDING)
    assert result.pr_summary

    # The run was persisted with a findings snapshot.
    listing = await runs.list_runs(repo_name="demo/repo")
    rows = [r for r in listing["runs"] if r["pr_id"] == pr_id]
    assert rows and rows[0]["status"] == "completed"
    detail = await runs.get_run(rows[0]["id"])
    assert detail and len(detail["findings"]) >= 1
    assert detail["languages"], "languages should be detected from the diff"
