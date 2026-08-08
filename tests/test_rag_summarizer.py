"""Tests for RAG retrieval graceful degradation and the summarizer agent."""
import app.services.rag as rag_module
from app.agents import summarizer
from app.agents.context import ReviewContext


async def test_rag_retrieve_disabled_returns_empty(monkeypatch):
    monkeypatch.setattr(rag_module.settings, "rag_enabled", False)
    assert await rag_module.retrieve("anything") == []


async def test_rag_retrieve_empty_query_returns_empty(monkeypatch):
    monkeypatch.setattr(rag_module.settings, "rag_enabled", True)
    assert await rag_module.retrieve("   ") == []


async def test_rag_retrieve_degrades_on_store_error(monkeypatch):
    monkeypatch.setattr(rag_module.settings, "rag_enabled", True)

    async def boom(*a, **k):
        raise RuntimeError("chroma down")

    # Force the seeding/query path to raise; retrieve must swallow it.
    monkeypatch.setattr(rag_module, "_ensure_seeded", boom)
    assert await rag_module.retrieve("build sql query") == []


async def test_summarizer_returns_text(monkeypatch):
    async def fake_text_stage(emitter, stage, model, **kwargs):
        # Assert the untrusted diff is wrapped before it reaches the model.
        assert "<untrusted_code_diff>" in kwargs["user_content"]
        return "## Summary\nAdds a method."

    monkeypatch.setattr(summarizer, "run_text_stage", fake_text_stage)
    ctx = ReviewContext(
        pr_id="1", repo_name="demo/repo", commit_sha="a",
        diff="@@ -1 +1 @@\n+x\n", title="t",
    )
    out = await summarizer.run(ctx)
    assert out.startswith("## Summary")
