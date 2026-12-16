"""RAG retrieval tool for agents."""

import json
from uuid import UUID
from typing import Any, Annotated
from langgraph.prebuilt import InjectedState

from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field
from sqlalchemy import bindparam, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from pgvector.sqlalchemy import Vector

from app.db.session import AsyncSessionLocal
from app.models.document import DocumentChunk
from app.services.embedding import get_embedding_service


class RAGRetrieveInput(BaseModel):
    """Input for RAG retrieval."""

    query: str = Field(
        ...,
        description="The user's question or topic to search for in the knowledge base."
    )

    k: int = Field(
        5,
        description="Maximum number of relevant document chunks to retrieve.",
        ge=1,
        le=20
    )

    document_type: str | None = Field(
        None,
        description=(
            "Optional metadata filter. Only provide this when the user explicitly "
            "requests a specific document type or the document type is established "
            "by trusted application context. Otherwise leave it null."
        )
    )

    specialty: str | None = Field(
        None,
        description=(
            "Optional medical specialty filter. Only provide this when the user "
            "explicitly requests a specialty or it is established by trusted "
            "application context. Otherwise leave it null."
        )
    )

    organization_id: UUID | None = Field(
        None,
        description=(
            "Organization scope supplied by trusted application context. "
            "Never invent or infer this value."
        )
    )


class RAGRetrieveTool(BaseTool):
    """Tool for retrieving medical knowledge from vector store."""

    name: str = "rag_retrieve"
    description: str = (
        "Retrieve relevant medical knowledge from the healthcare knowledge base. "
        "Use this tool when you need to answer medical questions, provide health information, "
        "or support clinical decision-making with evidence-based sources. "
        "Returns relevant document chunks with citations."
    )
    args_schema: type[BaseModel] = RAGRetrieveInput

    def _run(self, query: str, k: int = 5, document_type: str | None = None,
             specialty: str | None = None, organization_id: UUID | None = None) -> str:
        """Sync version - not used in async context."""
        raise NotImplementedError("Use async version")

    async def _arun(self, query: str, k: int = 5, document_type: str | None = None,
                    specialty: str | None = None, organization_id: UUID | None = None) -> str:
        """Async retrieval from vector store."""
        return await rag_retrieve(query, k, document_type, specialty, organization_id)


async def rag_retrieve(
    query: str,
    user_id: UUID,
    k: int = 5,
    document_type: str | None = None,
    specialty: str | None = None,
    organization_id: UUID | None = None,
) -> str:
    """
    Retrieve relevant document chunks using vector similarity search.

    Returns JSON string with retrieved documents and metadata.
    """
    # Get embedding for query
    embedding_service = get_embedding_service()
    query_embedding = await embedding_service.embed_query(query)

    # Build filter conditions
    filters = []
    params = {"query_embedding": query_embedding, "k": k}

    if not user_id:
        raise ValueError("Authenticated user context is required for RAG retrieval.")

    filters.append("d.uploaded_by_user_id = :user_id")
    params["user_id"] = str(user_id)

    filters.append(
        "(d.organization_id IS NULL OR d.organization_id = :organization_id)"
    )
    params["organization_id"] = (
        str(organization_id) if organization_id else None
    )

    if organization_id:
        filters.append("d.organization_id = :organization_id")
        params["organization_id"] = str(organization_id)

    if document_type:
        filters.append("d.document_type = :document_type")
        params["document_type"] = document_type

    if specialty:
        filters.append("d.specialty = :specialty")
        params["specialty"] = specialty

    filter_sql = " AND ".join(filters) if filters else "true"

    # Vector similarity search with pgvector
    # Using cosine distance (1 - cosine_similarity)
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

    return json.dumps({
        "query": query,
        "results": documents,
        "count": len(documents),
    }, default=str)


# Also expose as a simple @tool for easier use

# Also expose as a simple @tool for easier use
@tool
async def retrieve_medical_knowledge(
    query: str,
    k: int = 5,
    user_id: Annotated[
        UUID | None,
        InjectedState("user_id")
    ] = None,
    organization_id: Annotated[
        UUID | None,
        InjectedState("organization_id")
    ] = None,
) -> str:
    """
    Search the authenticated user's authorized healthcare documents.

    Search using the user's question and semantic similarity.
    Do not apply document type or specialty filters based on
    natural-language descriptions.

    User and organization IDs are injected by LangGraph.
    Never request these identifiers from the user.
    """
    if user_id is None:
        raise ValueError("Authenticated user context is missing.")

    return await rag_retrieve(
        query=query,
        user_id=user_id,
        k=k,
        document_type=None,
        specialty=None,
        organization_id=organization_id,
    )

