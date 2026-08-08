"""Server-Sent Events (SSE) endpoint for the real-time agent dashboard.

Streams :class:`~app.core.events.AgentEvent` updates for a given PR to the
browser as ``text/event-stream``. The client (dashboard / Next.js UI) consumes
these with a native ``EventSource`` and drives the live DAG visualization.

Late subscribers are safe: the event bus replays buffered history on subscribe,
so a dashboard opened after a run started still reconstructs full state.
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.core.config import settings
from app.core.events import AgentEvent, event_bus

logger = logging.getLogger(__name__)

router = APIRouter(prefix=settings.api_v1_prefix, tags=["stream"])

# Emit an SSE comment this often (seconds) to keep proxies from closing an idle
# connection while a long-running agent is still thinking.
_KEEPALIVE_SECONDS = 15.0


def _format_sse(event: AgentEvent) -> str:
    """Encode an event as an SSE ``message`` frame."""
    return f"event: agent_update\ndata: {event.model_dump_json()}\n\n"


@router.get("/stream/pr/{pr_id}")
async def stream_pr_events(pr_id: str, request: Request) -> StreamingResponse:
    """Stream live agent events for ``pr_id`` until the pipeline terminates."""
    queue = event_bus.subscribe(pr_id)

    async def event_generator():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=_KEEPALIVE_SECONDS)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"  # SSE comment; ignored by EventSource
                    continue

                yield _format_sse(event)
                if event.terminal:
                    break
        finally:
            event_bus.unsubscribe(pr_id, queue)
            logger.debug("SSE subscriber closed for PR %s", pr_id)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # disable nginx buffering for true streaming
        },
    )


__all__ = ["router"]
