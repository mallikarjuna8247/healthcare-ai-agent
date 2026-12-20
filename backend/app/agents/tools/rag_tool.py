
"""Patient-scoped RAG retrieval tool for healthcare agents."""

import json
from typing import Annotated
from uuid import UUID

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from app.services.vector_store import VectorStoreService


async def rag_retrieve(
    query: str,
    user_id: UUID,
    k: int = 5,
    document_type: str | None = None,
    specialty: str | None = None,
    organization_id: UUID | None = None,
    patient_id: UUID | None = None,
) -> str:
    """
    Retrieve medical document chunks for one authorized patient.

    Patient scope is mandatory. The uploader identity is not used
    as a substitute for patient ownership.
    """

    if user_id is None:
        raise ValueError(
            "Authenticated user context is required for RAG retrieval."
        )

    if patient_id is None:
        raise ValueError(
            "Patient context is required for RAG retrieval."
        )

    if not 1 <= k <= 20:
        raise ValueError("k must be between 1 and 20.")

    vector_store = VectorStoreService()

    documents = await vector_store.similarity_search(
        query=query,
        k=k,
        document_type=document_type,
        specialty=specialty,
        organization_id=organization_id,
        patient_id=patient_id,
    )

    return json.dumps(
        {
            "query": query,
            "results": documents,
            "count": len(documents),
        },
        default=str,
    )


@tool
async def retrieve_medical_knowledge(
    query: str,
    k: int = 5,
    user_id: Annotated[
        UUID | None,
        InjectedState("user_id"),
    ] = None,
    organization_id: Annotated[
        UUID | None,
        InjectedState("organization_id"),
    ] = None,
    patient_id: Annotated[
        UUID | None,
        InjectedState("patient_id"),
    ] = None,
) -> str:
    """
    Search medical documents belonging exclusively to the
    patient authorized by the application.

    User, organization and patient IDs are injected from
    trusted LangGraph state. Never request them from the user
    or accept them as model-generated tool arguments.
    """

    if user_id is None:
        raise ValueError("Authenticated user context is missing.")

    if patient_id is None:
        raise ValueError("Authorized patient context is missing.")

    return await rag_retrieve(
        query=query,
        user_id=user_id,
        k=k,
        document_type=None,
        specialty=None,
        organization_id=organization_id,
        patient_id=patient_id,
    )
