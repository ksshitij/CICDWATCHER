"""Tests for the human-in-the-loop approval gate."""
import asyncio

import pytest

from app.agents.schemas import IssueType, ReviewFinding, Severity, SynthesisResult
from app.core.hitl import Decision, ReviewDecision, ReviewGate


def _finding(severity: Severity, issue: IssueType = IssueType.SECURITY) -> ReviewFinding:
    return ReviewFinding(
        file_path="x.py",
        line_start=1,
        line_end=1,
        issue_type=issue,
        severity=severity,
        title="t",
        description="d",
        confidence_score=0.9,
    )


class TestPolicy:
    def test_critical_requires_approval(self):
        synth = SynthesisResult(findings=[_finding(Severity.CRITICAL, IssueType.BUG)])
        assert ReviewGate.requires_approval(synth) is True

    def test_security_high_requires_approval(self):
        synth = SynthesisResult(findings=[_finding(Severity.HIGH, IssueType.SECURITY)])
        assert ReviewGate.requires_approval(synth) is True

    def test_low_severity_auto_approves(self):
        synth = SynthesisResult(findings=[_finding(Severity.LOW, IssueType.STYLE)])
        assert ReviewGate.requires_approval(synth) is False

    def test_non_security_high_does_not_gate(self):
        synth = SynthesisResult(findings=[_finding(Severity.HIGH, IssueType.STYLE)])
        assert ReviewGate.requires_approval(synth) is False


class TestGateLifecycle:
    async def _drive(self, decision: ReviewDecision) -> ReviewDecision:
        gate = ReviewGate()
        synth = SynthesisResult(findings=[_finding(Severity.CRITICAL)])
        gate.open("pr", "repo", synth)
        task = asyncio.create_task(gate.wait("pr", timeout=5))
        await asyncio.sleep(0.01)
        assert not task.done()  # paused
        gate.resolve("pr", decision)
        return await asyncio.wait_for(task, timeout=2)

    async def test_approve_resumes(self):
        d = await self._drive(ReviewDecision(Decision.APPROVE, reviewer="lead"))
        assert d.decision is Decision.APPROVE and d.reviewer == "lead"

    async def test_pending_cleaned_up_after_decision(self):
        gate = ReviewGate()
        gate.open("pr", "repo", SynthesisResult(findings=[_finding(Severity.CRITICAL)]))
        task = asyncio.create_task(gate.wait("pr", timeout=5))
        await asyncio.sleep(0.01)
        gate.resolve("pr", ReviewDecision(Decision.REJECT, reviewer="lead"))
        await task
        assert gate.get("pr") is None

    async def test_timeout_raises(self):
        gate = ReviewGate()
        gate.open("pr", "repo", SynthesisResult(findings=[_finding(Severity.CRITICAL)]))
        with pytest.raises(asyncio.TimeoutError):
            await gate.wait("pr", timeout=1)
        assert gate.get("pr") is None  # cleaned up on timeout

    async def test_resolve_unknown_raises(self):
        gate = ReviewGate()
        with pytest.raises(KeyError):
            gate.resolve("nope", ReviewDecision(Decision.APPROVE))

    async def test_double_resolve_conflicts(self):
        gate = ReviewGate()
        gate.open("pr", "repo", SynthesisResult(findings=[_finding(Severity.CRITICAL)]))
        gate.resolve("pr", ReviewDecision(Decision.APPROVE, reviewer="a"))
        with pytest.raises(RuntimeError):
            gate.resolve("pr", ReviewDecision(Decision.REJECT, reviewer="b"))
