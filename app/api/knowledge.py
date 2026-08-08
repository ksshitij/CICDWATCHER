"""Knowledge base (RAG) management endpoints.

Ingest repository guidelines, architecture rules, and past-bug knowledge into the
ChromaDB vector store that agents retrieve from. Reviewer-role protected.
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.security import require_reviewer
from app.services import rag

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{settings.api_v1_prefix}/knowledge", tags=["knowledge"])


class KnowledgeDoc(BaseModel):
    id: str
    text: str
    metadata: dict[str, Any] | None = None


class IngestRequest(BaseModel):
    documents: list[KnowledgeDoc] = Field(..., min_length=1)


@router.get("/count")
async def knowledge_count(
    principal: dict[str, Any] = Depends(require_reviewer),
) -> dict[str, int]:
    """Return the number of documents in the knowledge collection."""
    return {"count": rag.count()}


@router.post("/seed", status_code=status.HTTP_202_ACCEPTED)
async def seed_knowledge(
    force: bool = False,
    principal: dict[str, Any] = Depends(require_reviewer),
) -> dict[str, int]:
    """Seed the default coding-guideline set (idempotent unless ``force``)."""
    total = await rag.seed_defaults(force=force)
    return {"count": total}


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def ingest_knowledge(
    body: IngestRequest,
    principal: dict[str, Any] = Depends(require_reviewer),
) -> dict[str, int]:
    """Upsert repository knowledge documents into the vector store."""
    try:
        total = await rag.ingest(
            ids=[d.id for d in body.documents],
            documents=[d.text for d in body.documents],
            metadatas=[d.metadata or {} for d in body.documents],
        )
    except Exception as exc:  # embedding / store failure
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Knowledge ingestion failed: {exc}",
        )
    return {"count": total}


__all__ = ["router"]
