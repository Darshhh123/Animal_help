"""Question-to-knowledge retrieval."""

from typing import Any

from .embeddings import embed_texts
from .vector_store import search_chunks


def retrieve(question: str, limit: int = 4) -> list[dict[str, Any]]:
    """Return the most relevant knowledge chunks with source details."""
    question = question.strip()
    if not question:
        return []
    result = search_chunks(embed_texts([question])[0], limit=limit)
    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]
    return [
        {
            "content": document,
            "source_filename": metadata.get("source_filename"),
            "page_number": metadata.get("page_number"),
            "distance": distances[index] if index < len(distances) else None,
        }
        for index, (document, metadata) in enumerate(zip(documents, metadatas))
    ]
