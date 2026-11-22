"""Persistent ChromaDB access for AnimalCare knowledge chunks."""

from pathlib import Path
from typing import Any, Sequence

COLLECTION_NAME = "animalcare_knowledge"
VECTOR_STORE_DIR = Path(__file__).resolve().parents[2] / "vector_store"


def get_collection():
    """Return the persistent knowledge collection, creating it if needed."""
    # Import lazily so unrelated API routes can still start if an optional
    # Chroma telemetry dependency is temporarily inconsistent.
    import chromadb

    VECTOR_STORE_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(VECTOR_STORE_DIR))
    return client.get_or_create_collection(name=COLLECTION_NAME)


def add_chunks(
    ids: Sequence[str],
    documents: Sequence[str],
    embeddings: Sequence[Sequence[float]],
    metadatas: Sequence[dict[str, Any]],
) -> None:
    if not ids:
        return
    get_collection().upsert(
        ids=list(ids),
        documents=list(documents),
        embeddings=[list(item) for item in embeddings],
        metadatas=list(metadatas),
    )


def search_chunks(query_embedding: Sequence[float], limit: int = 4) -> dict[str, Any]:
    """Return nearest chunks and their metadata; empty collections are valid."""
    collection = get_collection()
    if collection.count() == 0:
        return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}
    return collection.query(
        query_embeddings=[list(query_embedding)],
        n_results=min(limit, collection.count()),
        include=["documents", "metadatas", "distances"],
    )


def list_documents() -> list[dict[str, Any]]:
    """Return one summary per source filename in the collection."""
    result = get_collection().get(include=["metadatas"])
    summaries: dict[str, dict[str, Any]] = {}
    for metadata in result.get("metadatas") or []:
        source = metadata.get("source_filename")
        if not source:
            continue
        item = summaries.setdefault(source, {"filename": source, "chunks": 0, "pages": set()})
        item["chunks"] += 1
        if metadata.get("page_number") is not None:
            item["pages"].add(metadata["page_number"])
    return [
        {**item, "pages": sorted(item["pages"])}
        for item in sorted(summaries.values(), key=lambda value: value["filename"].lower())
    ]


def has_document(filename: str) -> bool:
    return any(item["filename"] == filename for item in list_documents())


def delete_document(filename: str) -> int:
    """Remove only one document's chunks from the persistent collection."""
    collection = get_collection()
    matches = collection.get(where={"source_filename": filename}, include=["metadatas"])
    ids = matches.get("ids") or []
    if ids:
        collection.delete(ids=ids)
    return len(ids)


def document_hash(filename: str) -> str | None:
    result = get_collection().get(where={"source_filename": filename}, include=["metadatas"])
    for metadata in result.get("metadatas") or []:
        value = metadata.get("document_hash")
        if value:
            return str(value)
    return None
