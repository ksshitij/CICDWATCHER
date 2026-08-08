"""Global test configuration.

Sets environment defaults before the app package (and its settings singleton)
are imported, and ensures the repo root is importable. Tests are hermetic and
offline: a throwaway SQLite DB, JWT secret for auth tests, and no LLM calls.
"""
import os
import sys
from pathlib import Path

# Keep tests hermetic and offline.
os.environ.setdefault("LANGFUSE_ENABLED", "false")
os.environ.setdefault("GITHUB_WEBHOOK_SECRET", "test-secret")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./.test-reviews.db")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-0123456789abcdef")
os.environ.setdefault("AUTH_ENABLED", "true")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")

sys.path.insert(0, str(Path(__file__).resolve().parent))
