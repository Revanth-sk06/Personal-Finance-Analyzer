"""
app/core/embeddings.py — Abstraction layer for creating vector embeddings.
"""

from typing import List

from phi.embedder.openai import OpenAIEmbedder

from app.config import get_settings


def get_embedder() -> OpenAIEmbedder:
    """
    Returns an instance of an embedder for vector search.
    Currently uses OpenAI for text-embedding-3-small (1536 dims) to match our DB schema.
    """
    settings = get_settings()
    
    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY must be set for pgvector embedding support.")
        
    return OpenAIEmbedder(
        model="text-embedding-3-small",
        api_key=settings.openai_api_key,
        dimensions=1536,
    )

def get_embedding(text: str) -> List[float]:
    """Synchronously get an embedding for a single string."""
    embedder = get_embedder()
    return embedder.get_embedding(text)
