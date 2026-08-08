"""Tests for multi-language detection and syntax verification."""
from app.core import languages
from app.core.guardrails import verify_ast_syntax
from app.core.languages import detect_language, languages_from_diff, verify_code_syntax

_DIFF = """\
diff --git a/app/users.py b/app/users.py
index 111..222 100644
--- a/app/users.py
+++ b/app/users.py
@@ -10,7 +10,7 @@ def get_user(user_id):
-        query = "SELECT * FROM users WHERE id = " + str(user_id)
+        query = "SELECT * FROM users WHERE id = %s"
diff --git a/legacy/payroll.cob b/legacy/payroll.cob
index 333..444 100644
--- a/legacy/payroll.cob
+++ b/legacy/payroll.cob
@@ -40,7 +40,7 @@
-     MOVE 0 TO WS-TOTAL.
+     MOVE 1 TO WS-TOTAL.
"""


class TestDetection:
    def test_python_extension(self):
        info = detect_language("app/users.py")
        assert info.key == "python"
        assert info.display == "Python"

    def test_legacy_cobol(self):
        info = detect_language("legacy/payroll.cob")
        assert info.key == "cobol"
        assert info.display == "COBOL"

    def test_legacy_fortran(self):
        assert detect_language("old/solver.f90").key == "fortran"

    def test_js_and_ts(self):
        assert detect_language("web/app.tsx").key == "tsx"
        assert detect_language("web/app.js").key == "javascript"

    def test_unknown_returns_empty_key(self):
        info = detect_language("blob.xyzabc")
        assert info.key == ""

    def test_diff_extracts_languages(self):
        langs = languages_from_diff(_DIFF)
        keys = {l.key for l in langs}
        assert "python" in keys
        assert "cobol" in keys


class TestVerification:
    def test_valid_python(self):
        assert verify_code_syntax("def f():\n    return 1\n", "python") is True

    def test_invalid_python(self):
        assert verify_code_syntax("def f(:\n    return", "python") is False

    def test_valid_javascript(self):
        assert verify_code_syntax("function f() { return [1, 2]; }", "javascript") is True

    def test_invalid_javascript(self):
        assert verify_code_syntax("function f() { return [1,2; }", "javascript") is False

    def test_valid_cobol_heuristic_fallback(self):
        # Cobol grammar may or may not be present; the heuristic must still pass valid code.
        assert verify_code_syntax(
            "       IDENTIFICATION DIVISION.\n       PROGRAM-ID. TEST.",
            "cobol",
        ) is True

    def test_empty_is_invalid(self):
        assert verify_ast_syntax("   ", "python") is False

    def test_unknown_language_falls_back_to_heuristic(self):
        assert verify_code_syntax("if (a == 1) { return b; }", "xyzlang") is True
        assert verify_code_syntax("if (a == 1 { return b; }", "xyzlang") is False
