"""Agent-facing wrapper around the existing local RAG retriever."""

from typing import Any

from ..rag.retriever import retrieve


def search_pet_care_knowledge(question: str, limit: int = 4) -> list[dict[str, Any]]:
    """Return relevant pet-care chunks without exposing vector-store internals."""
    return retrieve(question, limit=limit)
