"""Local git repository watcher (plan.md §9 extension).

Watches a directory on disk as a git repository, reads *new* commits (branches,
checkouts, merges included) and pushes each through the review pipeline. Runs are
recorded in History and their agent events are streamed to the dashboard over
SSE exactly like webhook-triggered PRs.

Design notes:
* Git access shells out to the system ``git`` binary (list-args, never a shell)
  so there is no heavy dependency and no command-injection surface.
* Progress is tracked in a small JSON state file (``.data/local_watcher.json``)
  so restarts never re-review an already-processed commit, and a full re-scan
  happens when the state file is removed.
* ``pr_id`` for a local commit is its short SHA, and ``repo_name`` is the
  repository folder name — the same values the SSE stream and History expect.
"""
from __future__ import annotations

import asyncio
import json
import logging
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import settings
from app.core.guardrails import scrub_secrets_and_pii

logger = logging.getLogger(__name__)

_STATE_DIR = Path(".data")
_STATE_FILE = _STATE_DIR / "local_watcher.json"
_HEAD_PSEUDO_REF = "HEAD"


@dataclass
class LocalCommit:
    """A commit discovered in the watched repository."""

    sha: str
    short_sha: str
    title: str
    author: str | None
    author_email: str | None
    description: str
    diff: str
    branch: str

    @property
    def pr_id(self) -> str:
        return self.short_sha


@dataclass
class RepoState:
    """Persisted per-repository processing state."""

    repo: str = ""
    head_sha: str = ""
    branch: str = ""
    processed: list[str] = field(default_factory=list)

    def is_processed(self, sha: str) -> bool:
        return sha in self.processed


class LocalRepoError(RuntimeError):
    """Raised when the configured path is not a usable git repository."""


# ── Git plumbing (subprocess, no shell) ────────────────────────────────


def _run_git(path: Path, *args: str) -> str:
    """Run a git command inside ``path``; return stdout (or "" on failure)."""
    cmd = ["git", "-C", str(path), *args]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        logger.warning("git command failed %s: %s", args, exc)
        return ""
    if proc.returncode != 0:
        logger.warning("git %s -> rc=%d: %s", args[0], proc.returncode, proc.stderr.strip()[:300])
        return ""
    return proc.stdout


def _git_ok(path: Path) -> bool:
    return _run_git(path, "rev-parse", "--is-inside-work-tree").strip() == "true"


def _rev_parse(path: Path, rev: str) -> str:
    return _run_git(path, "rev-parse", "--verify", f"{rev}^{{commit}}").strip()


def _head_branch(path: Path) -> str:
    branch = _run_git(path, "branch", "--show-current").strip()
    if branch:
        return branch
    return _run_git(path, "rev-parse", "--abbrev-ref", "HEAD").strip() or _HEAD_PSEUDO_REF


def _commit_meta(path: Path, sha: str) -> tuple[str, str | None, str | None, str, str]:
    """Return ``(subject, author, author_email, body)`` for ``sha``."""
    out = _run_git(
        path,
        "log",
        "-1",
        "--format=%s%n%an%n%ae%n%b",
        sha,
    )
    lines = out.split("\n", 3)
    subject = lines[0] if lines else ""
    author = lines[1] if len(lines) > 1 else None
    email = lines[2] if len(lines) > 2 else None
    body = lines[3].strip() if len(lines) > 3 else ""
    return subject, author, email, body


def _commit_diff(path: Path, sha: str) -> str:
    """Return the unified diff introduced by ``sha`` (parent..commit)."""
    diff = _run_git(path, "show", "--format=", "--no-color", "--unified=5", sha)
    if not diff.strip():
        # Merge commits produce an empty combined diff; fall back to first parent.
        diff = _run_git(path, "diff", f"{sha}^1", sha, "--no-color")
    return diff


# ── State file persistence ─────────────────────────────────────────────


def _load_state() -> dict[str, dict]:
    try:
        data = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_state(state: dict[str, dict]) -> None:
    try:
        _STATE_DIR.mkdir(parents=True, exist_ok=True)
        _STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except OSError:
        logger.exception("Could not persist local watcher state to %s", _STATE_FILE)


# ── Repository scanning ────────────────────────────────────────────────


class LocalRepoWatcher:
    """Stateful scanner over a single configured local git repository."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).resolve()
        self._state: RepoState | None = None
        self._semaphore = asyncio.Semaphore(max(1, settings.local_repo_max_concurrency))
        self._pending: list[str] = []
        self._dispatched: list[dict] = []

    # ── introspection ───────────────────────────────────────────────────

    def configured(self) -> bool:
        return bool(self.path.name)

    def available(self) -> bool:
        return self.path.is_dir() and _git_ok(self.path)

    @property
    def state(self) -> RepoState:
        if self._state is None:
            self._state = self._load()
        return self._state

    def _load(self) -> RepoState:
        all_state = _load_state()
        key = str(self.path)
        raw = all_state.get(key, {})
        return RepoState(
            repo=key,
            head_sha=raw.get("head_sha", ""),
            branch=raw.get("branch", ""),
            processed=list(raw.get("processed", [])),
        )

    def _flush(self) -> None:
        all_state = _load_state()
        st = self.state
        all_state[str(self.path)] = {
            "head_sha": st.head_sha,
            "branch": st.branch,
            "processed": st.processed[-5000:],
        }
        _save_state(all_state)

    def snapshot(self) -> dict:
        """Dashboard-friendly status snapshot."""
        st = self.state
        processed_info = self._dispatched[: settings.local_repo_status_limit]
        return {
            "repo_path": str(self.path),
            "repo_name": self.path.name,
            "configured": self.configured(),
            "available": self.available(),
            "branch": st.branch or None,
            "head_sha": st.head_sha or None,
            "last_processed_sha": st.processed[-1] if st.processed else None,
            "processed_count": len(st.processed),
            "pending_count": len(self._pending),
            "recent": processed_info,
        }

    # ── scanning ───────────────────────────────────────────────────────

    def _refresh_head(self) -> None:
        st = self.state
        st.head_sha = _rev_parse(self.path, _HEAD_PSEUDO_REF) or st.head_sha
        st.branch = _head_branch(self.path) or st.branch

    def _candidate_shas(self, initial: bool = False) -> list[str]:
        """Return SHAs that still need a review (oldest first).

        With ``initial=True`` the most recent ``local_repo_initial_commits``
        commits are candidates; otherwise only commits after the last processed
        one are considered.
        """
        st = self.state
        if initial:
            out = _run_git(
                self.path,
                "log",
                f"-n{settings.local_repo_initial_commits}",
                "--format=%H",
                _HEAD_PSEUDO_REF,
            )
        elif st.processed:
            anchor = st.processed[-1]
            out = _run_git(self.path, "log", "--format=%H", f"{anchor}..{_HEAD_PSEUDO_REF}")
        else:
            out = _run_git(self.path, "log", f"-n{settings.local_repo_initial_commits}", "--format=%H", _HEAD_PSEUDO_REF)

        shas = [line.strip() for line in out.splitlines() if line.strip()]
        return [sha for sha in reversed(shas) if not st.is_processed(sha)]

    def _read_commit(self, sha: str) -> LocalCommit | None:
        subject, author, email, body = _commit_meta(self.path, sha)
        if not subject:
            return None
        diff = scrub_secrets_and_pii(_commit_diff(self.path, sha))
        return LocalCommit(
            sha=sha,
            short_sha=sha[:8],
            title=subject,
            author=author,
            author_email=email,
            description=body,
            diff=diff,
            branch=self.state.branch,
        )

    def mark_processed(self, commit: LocalCommit) -> None:
        """Record ``commit`` as processed and persist state."""
        st = self.state
        if not st.processed or st.processed[-1] != commit.sha:
            st.processed.append(commit.sha)
        st.head_sha = commit.sha
        st.branch = commit.branch or st.branch
        self._flush()

    def mark_pending(self, shas: list[str]) -> None:
        """Register SHAs queued for review (reported via status)."""
        self._pending = [s for s in shas if s not in self._pending]

    def record_dispatched(self, commit: LocalCommit) -> None:
        self._dispatched.insert(
            0,
            {
                "sha": commit.short_sha,
                "title": commit.title,
                "author": commit.author,
                "pr_id": commit.pr_id,
                "diff_chars": len(commit.diff),
                "dispatched_at": commit.sha,
            },
        )

    def mark_done(self, sha: str) -> None:
        self._pending = [s for s in self._pending if s != sha]

    # ── dispatch ───────────────────────────────────────────────────────

    def build_context(self, commit: LocalCommit):
        """Build a ReviewContext for ``commit`` (lazy import avoids cycles)."""
        from app.agents.context import ReviewContext

        return ReviewContext(
            pr_id=commit.pr_id,
            repo_name=self.path.name,
            commit_sha=commit.sha,
            diff=commit.diff,
            author=commit.author,
            title=commit.title,
            description=commit.description,
            hitl_enabled=False if settings.local_repo_auto_approve else None,
        )

    async def dispatch(self, commit: LocalCommit, run_review) -> None:
        """Run the pipeline for ``commit`` under the concurrency limiter."""
        async with self._semaphore:
            await run_review(self.build_context(commit))

    async def scan_once(self, run_review, initial: bool = False) -> list[str]:
        """Discover and dispatch reviews for all unprocessed commits.

        Returns the SHAs dispatched (empty when there is nothing new). Marks
        commits processed *before* running so restarts never re-review them.
        """
        if not self.available():
            raise LocalRepoError(f"Not a git repository: {self.path}")

        self._refresh_head()
        candidates = self._candidate_shas(initial=initial)
        if not candidates:
            self._flush()
            return []

        self.mark_pending(candidates)
        tasks: list[asyncio.Task] = []
        dispatched: list[str] = []
        for sha in candidates:
            commit = self._read_commit(sha)
            if commit is None:
                continue
            self.mark_processed(commit)
            self.record_dispatched(commit)
            dispatched.append(sha)
            task = asyncio.create_task(self.dispatch(commit, run_review))
            task.add_done_callback(lambda _t, s=sha: self.mark_done(s))
            tasks.append(task)

        logger.info(
            "Local repo %s: dispatched %d commit(s) for review%s",
            self.path.name,
            len(tasks),
            " (initial backfill)" if initial else "",
        )
        return dispatched

    def head_sha(self) -> str:
        self._refresh_head()
        return self.state.head_sha


# Process-wide watcher instance created from config (None when disabled).
_watcher: LocalRepoWatcher | None = None


def get_watcher() -> LocalRepoWatcher | None:
    """Return the process-wide watcher, creating it lazily from settings."""
    global _watcher
    if _watcher is None and settings.local_repo_path.strip():
        _watcher = LocalRepoWatcher(settings.local_repo_path)
    return _watcher


__all__ = ["LocalCommit", "LocalRepoWatcher", "LocalRepoError", "get_watcher"]
