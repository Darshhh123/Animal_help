"""PDF extraction, chunking, embedding, and persistent ingestion."""

import hashlib
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pymupdf
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .embeddings import embed_texts
from ..database import connect, record_activity
from .vector_store import add_chunks, delete_document, document_hash

logger = logging.getLogger(__name__)


def document_category(filename: str) -> str:
    lower = filename.lower()
    if 'dog' in lower:
        return 'Dog'
    if 'cat' in lower:
        return 'Cat'
    return 'General'


def ingest_pdf(pdf_path: Path) -> int:
    """Ingest one PDF and return its number of stored chunks.

    A source filename already present in the collection is skipped so repeated
    application starts or repeated uploads do not duplicate knowledge.
    """
    filename = pdf_path.name
    category = document_category(filename)
    stable_id = str(uuid.uuid5(uuid.NAMESPACE_URL, 'animalcare:' + filename))
    file_hash = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    file_size = pdf_path.stat().st_size
    current_hash = document_hash(filename)
    if current_hash == file_hash:
        with connect() as conn:
            conn.execute(
                "UPDATE knowledge_documents SET file_size=?, status='indexed', category=?, error=NULL WHERE filename=?",
                (file_size, category, filename),
            )
        logger.info("Skipping unchanged document: %s", filename)
        return 0

    with connect() as conn:
        conn.execute(
            """INSERT INTO knowledge_documents(filename, document_id, document_hash, file_size, category, status, error)
               VALUES (?, ?, ?, ?, ?, 'processing', NULL)
               ON CONFLICT(filename) DO UPDATE SET document_hash=excluded.document_hash,
               file_size=excluded.file_size, category=excluded.category, status='processing', error=NULL""",
            (filename, stable_id, file_hash, file_size, category),
        )
    record_activity('processing', 'Started PDF indexing', filename)

    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=150)
    documents: list[str] = []
    metadatas: list[dict[str, object]] = []
    try:
        with pymupdf.open(pdf_path) as pdf:
            for page_number, page in enumerate(pdf, start=1):
                text = page.get_text("text").strip()
                if not text:
                    continue
                for chunk_index, chunk in enumerate(splitter.split_text(text)):
                    documents.append(chunk)
                    metadatas.append(
                        {
                            "source_filename": filename,
                            "page_number": page_number,
                            "chunk_id": chunk_index,
                            "document_hash": file_hash,
                            "category": category,
                            "document_id": stable_id,
                        }
                    )
    except Exception as error:
        with connect() as conn:
            conn.execute("UPDATE knowledge_documents SET status='failed', error=? WHERE filename=?", (str(error)[:500], filename))
        record_activity('failed', 'PDF indexing failed', filename)
        logger.exception("Could not read PDF %s", filename)
        return 0

    if not documents:
        with connect() as conn:
            conn.execute("UPDATE knowledge_documents SET status='no_text', chunk_count=0, last_indexed_at=? WHERE filename=?", (datetime.now(timezone.utc).isoformat(), filename))
        record_activity('failed', 'PDF contains no extractable text', filename)
        logger.warning("No extractable text found in %s", filename)
        return 0

    ids = [
        hashlib.sha256(
            f"{filename}:{file_hash}:{metadata['page_number']}:{metadata['chunk_id']}".encode()
        ).hexdigest()
        for metadata in metadatas
    ]
    delete_document(filename)
    add_chunks(ids, documents, embed_texts(documents), metadatas)
    with connect() as conn:
        conn.execute(
            "UPDATE knowledge_documents SET status='indexed', chunk_count=?, last_indexed_at=?, error=NULL WHERE filename=?",
            (len(documents), datetime.now(timezone.utc).isoformat(), filename),
        )
    record_activity('indexed', 'PDF indexing completed', filename)
    logger.info("Ingested %d chunks from %s", len(documents), filename)
    return len(documents)


def ingest_directory(directory: Path) -> dict[str, int]:
    """Ingest every PDF in a directory and return per-file chunk counts."""
    paths = {path.name: path for path in directory.glob("*.pdf")}
    results = {name: ingest_pdf(path) for name, path in sorted(paths.items())}
    with connect() as conn:
        known = [row[0] for row in conn.execute("SELECT filename FROM knowledge_documents WHERE status != 'deleted'").fetchall()]
    for filename in known:
        if filename not in paths:
            delete_document(filename)
            with connect() as conn:
                conn.execute("UPDATE knowledge_documents SET status='deleted', chunk_count=0 WHERE filename=?", (filename,))
            record_activity('deleted', 'PDF removed from watched folder', filename)
    return results
