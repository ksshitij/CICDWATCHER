"""Tests for the SSE event bus and cost-tracking emitter."""
from app.core.events import EventBus, ReviewEmitter, Stage, Status
from app.core.llm import TokenUsage


def test_history_replayed_to_late_subscriber():
    bus = EventBus()
    emitter = ReviewEmitter("pr", bus)
    emitter.completed(Stage.TRIAGE, message="done")
    # Subscribe AFTER the event was published.
    queue = bus.subscribe("pr")
    event = queue.get_nowait()
    assert event.stage is Stage.TRIAGE
    assert event.status is Status.COMPLETED


def test_cumulative_cost_and_tokens_accumulate():
    bus = EventBus()
    emitter = ReviewEmitter("pr", bus)
    model = "azure/genailab-maas-gpt-4o-mini"
    emitter.completed(Stage.TRIAGE, model=model, usage=TokenUsage(1000, 200, 1200))
    emitter.completed(Stage.SECURITY, model=model, usage=TokenUsage(2000, 500, 2500))
    queue = bus.subscribe("pr")
    first = queue.get_nowait()
    second = queue.get_nowait()
    assert first.cumulative_tokens == 1200
    assert second.cumulative_tokens == 3700
    assert second.cumulative_cost_usd > first.cumulative_cost_usd > 0


def test_terminal_event_flag():
    bus = EventBus()
    emitter = ReviewEmitter("pr", bus)
    emitter.finished("all done")
    event = bus.subscribe("pr").get_nowait()
    assert event.terminal is True
    assert event.status is Status.DONE


def test_reset_clears_history():
    bus = EventBus()
    emitter = ReviewEmitter("pr", bus)
    emitter.completed(Stage.TRIAGE)
    bus.reset("pr")
    assert bus.subscribe("pr").empty()


def test_unsubscribe_stops_delivery():
    bus = EventBus()
    queue = bus.subscribe("pr")
    bus.unsubscribe("pr", queue)
    ReviewEmitter("pr", bus).completed(Stage.TRIAGE)
    assert queue.empty()
