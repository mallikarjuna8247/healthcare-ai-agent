"""Vector store service for pgvector operations."""

from typing import Any
from uuid import UUID

from sqlalchemy import bindparam, select, text
from pgvector.sqlalchemy import Vector
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.services.embedding import get_embedding_service


class VectorStoreService:
    """Service for vector store operations with pgvector."""

    def __init__(self):
        self.embedding_service = get_embedding_service()

    
    async def add_chunks(
        self,
        document_id: UUID,
        chunks: list[dict[str, Any]],
        session: AsyncSession | None = None,
    ) -> int:
        """Add document chunks with embeddings to vector store."""

        if not chunks:
            return 0

        # Generate embeddings for all chunks
        texts = [chunk["content"] for chunk in chunks]
        embeddings = await self.embedding_service.embed_documents(texts)

        # Validate embedding count before inserting chunks
        if len(embeddings) != len(chunks):
            raise ValueError(
                f"Embedding count mismatch: expected {len(chunks)}, "
                f"received {len(embeddings)}"
            )

        # Insert chunks
        inserted = 0

        for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
            chunk_obj = DocumentChunk(
                document_id=document_id,
                chunk_index=chunk.get("chunk_index", i),
                content=chunk["content"],
                token_count=chunk.get(
                    "token_count",
                    len(chunk["content"].split()),
                ),
                embedding=embedding,
                meta=chunk.get("metadata", {}),
            )

            if session:
                session.add(chunk_obj)
            else:
                async with AsyncSessionLocal() as s:
                    s.add(chunk_obj)
                    await s.commit()

            inserted += 1

        return inserted


    
    
    async def similarity_search(
        self,
        query: str,
        k: int = 5,
        document_type: str | None = None,
        specialty: str | None = None,
        organization_id: UUID | None = None,
        patient_id: UUID | None = None,
    ) -> list[dict[str, Any]]:
        """Perform patient-scoped vector similarity search."""

        # Fail closed before generating embeddings or querying the database.
        if patient_id is None:
            raise ValueError(
                "Patient context is required for medical document retrieval."
            )

        query_embedding = await self.embedding_service.embed_query(query)

        filters = [
            "d.patient_id = :patient_id",
            "d.organization_id IS NOT DISTINCT FROM :organization_id",
        ]

        params = {
            "query_embedding": query_embedding,
            "k": k,
            "patient_id": str(patient_id),
            "organization_id": (
                str(organization_id) if organization_id is not None else None
            ),
        }

        if document_type:
            filters.append("d.document_type = :document_type")
            params["document_type"] = document_type

        if specialty:
            filters.append("d.specialty = :specialty")
            params["specialty"] = specialty

        filter_sql = " AND ".join(filters)

        sql = f"""
            SELECT
                dc.id as chunk_id,
                dc.content,
                dc.token_count,
                dc.metadata as chunk_metadata,
                d.id as document_id,
                d.filename,
                d.document_type,
                d.specialty,
                d.language,
                1 - (dc.embedding <=> :query_embedding) as similarity_score
            FROM document_chunks dc
            JOIN documents d ON dc.document_id = d.id
            WHERE dc.embedding IS NOT NULL
            AND UPPER(d.status) = 'COMPLETED'
            AND {filter_sql}
            ORDER BY dc.embedding <=> :query_embedding
            LIMIT :k
        """

        query_stmt = text(sql).bindparams(
            bindparam("query_embedding", type_=Vector(1024))
        )

        async with AsyncSessionLocal() as session:
            result = await session.execute(query_stmt, params)
            rows = result.fetchall()

        documents = []

        for row in rows:
            documents.append({
                "chunk_id": str(row.chunk_id),
                "document_id": str(row.document_id),
                "content": row.content,
                "token_count": row.token_count,
                "metadata": row.chunk_metadata,
                "filename": row.filename,
                "document_type": row.document_type,
                "specialty": row.specialty,
                "language": row.language,
                "similarity_score": float(row.similarity_score),
            })

        return documents



    
    async def hybrid_search(
        self,
        query: str,
        k: int = 5,
        document_type: str | None = None,
        specialty: str | None = None,
        organization_id: UUID | None = None,
        keyword_weight: float = 0.3,
        patient_id: UUID | None = None,
    ) -> list[dict[str, Any]]:
        """Perform patient-scoped hybrid search."""

        if patient_id is None:
            raise ValueError(
                "Patient context is required for medical document retrieval."
            )

        # Currently falls back to vector similarity search.
        # Future keyword/BM25 retrieval must use the same patient scope.
        return await self.similarity_search(
            query=query,
            k=k,
            document_type=document_type,
            specialty=specialty,
            organization_id=organization_id,
            patient_id=patient_id,
        )


    async def delete_document_chunks(self, document_id: UUID) -> int:
        """Delete all chunks for a document."""
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(DocumentChunk).where(DocumentChunk.document_id == document_id)
            )
            chunks = result.scalars().all()
            count = len(chunks)
            for chunk in chunks:
                await session.delete(chunk)
            await session.commit()
        return count

    async def get_document_chunk_count(self, document_id: UUID) -> int:
        """Get count of chunks for a document."""
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(DocumentChunk).where(DocumentChunk.document_id == document_id)
            )
            return len(result.scalars().all())

    async def update_document_progress(
        self,
        document_id: UUID,
        chunk_count: int | None = None,
        embedded_count: int | None = None,
        status: DocumentStatus | None = None,
    ) -> None:
        """Update document processing progress."""
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Document).where(Document.id == document_id)
            )
            document = result.scalar_one_or_none()
            if document:
                if chunk_count is not None:
                    document.chunk_count = chunk_count
                if embedded_count is not None:
                    document.embedded_count = embedded_count
                if status is not None:
                    document.status = status
                await session.commit()
