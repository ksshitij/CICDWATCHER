"""Tests for the deterministic offline (mock) LLM stand-in."""
from app.agents.schemas import AgentReport, IssueType, TriageDecision
from app.core.mock_llm import mock_report, mock_triage, mock_usage, diff_added_lines

_DIFF = """\
diff --git a/db/user_repo.py b/db/user_repo.py
--- a/db/user_repo.py
+++ b/db/user_repo.py
@@ -12,6 +12,8 @@ def get_user(user_id):
     query = "SELECT * FROM users WHERE id = " + user_id
     return db.execute(query)
+    if user_id in cache:
+        return cache[user_id]
+    query = "SELECT * FROM users WHERE id = " + user_id
+    api_key = "AKIAIOSFODNN7EXAMPLE"
"""


class TestDiffParsing:
    def test_added_lines_anchored(self):
        lines = diff_added_lines(_DIFF)
        assert lines, "expected added lines"
        # Context occupies lines 12-13; added lines start at 14. The SQL
        # concatenation is the second added line → new-side line 16.
        assert (16, '    query = "SELECT * FROM users WHERE id = " + user_id', "db/user_repo.py") in lines


class TestMockTriage:
    def test_routes_security(self):
        decision = mock_triage(_DIFF)
        assert isinstance(decision, TriageDecision)
        assert decision.requires_security_review is True
        assert decision.affected_files == ["db/user_repo.py"]
        assert decision.is_trivial is False

    def test_trivial_diff_short_circuits(self):
        trivial = "diff --git a/x.py b/x.py\n@@ -1 +1 @@\n-# hi\n+# hello\n"
        decision = mock_triage(trivial)
        assert decision.is_trivial is True


class TestMockReport:
    def test_finds_sql_injection(self):
        report = mock_report(_DIFF, agent="code_reviewer")
        assert isinstance(report, AgentReport)
        issues = {f.issue_type for f in report.findings}
        assert IssueType.SECURITY in issues

    def test_security_agent_only_reports_security(self):
        report = mock_report(_DIFF, agent="security")
        assert all(f.issue_type is IssueType.SECURITY for f in report.findings)

    def test_findings_are_deterministic(self):
        a = mock_report(_DIFF, agent="code_reviewer")
        b = mock_report(_DIFF, agent="code_reviewer")
        assert [f.title for f in a.findings] == [f.title for f in b.findings]


class TestMockUsage:
    def test_usage_reports_tokens(self):
        usage = mock_usage(1000, 400)
        assert usage.total_tokens >= usage.prompt_tokens + usage.completion_tokens
        assert usage.total_tokens >= 15
