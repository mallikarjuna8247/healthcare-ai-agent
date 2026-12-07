"""Embedding service for vector generation."""

from functools import lru_cache
from typing import Any

from langchain_aws import BedrockEmbeddings

from app.core.config import settings


class EmbeddingService:
    """Service for generating embeddings using AWS Bedrock."""

    def __init__(self):
        self.embeddings = BedrockEmbeddings(
            model_id=settings.EMBEDDING_MODEL_ID,
            region_name=settings.AWS_REGION,
        )
        self.dimensions = settings.EMBEDDING_DIMENSIONS

    async def embed_query(self, text: str) -> list[float]:
        """Generate embedding for a query string."""
        return await self.embeddings.aembed_query(text)

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple documents."""
        return await self.embeddings.aembed_documents(texts)

    def embed_query_sync(self, text: str) -> list[float]:
        """Synchronous embedding for query."""
        return self.embeddings.embed_query(text)

    def embed_documents_sync(self, texts: list[str]) -> list[list[float]]:
        """Synchronous embedding for documents."""
        return self.embeddings.embed_documents(texts)


@lru_cache
def get_embedding_service() -> EmbeddingService:
    """Get singleton embedding service instance."""
    return EmbeddingService()