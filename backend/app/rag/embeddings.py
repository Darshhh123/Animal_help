"""Local sentence-transformer embeddings used by the knowledge base."""

from functools import lru_cache
from typing import Sequence

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def get_embedding_model():
    """Load one reusable embedding model for the process."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def embed_texts(texts: Sequence[str]) -> list[list[float]]:
    """Embed text locally and return Chroma-compatible Python lists."""
    if not texts:
        return []
    embeddings = get_embedding_model().encode(
        list(texts), convert_to_numpy=True, show_progress_bar=False
    )
    return embeddings.tolist()
