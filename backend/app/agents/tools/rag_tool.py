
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
    user_role: str,
    k: int = 5,
    document_type: str | None = None,
    specialty: str | None = None,
    organization_id: UUID | None = None,
    patient_id: UUID | None = None,
) -> str:
    """Retrieve medical documents within the authorized patient scope."""

    if user_id is None:
        raise ValueError("Authenticated user context is required.")

    if patient_id is None:
        raise ValueError("Patient context is required.")

    if user_role == "doctor":
        if organization_id is None:
            raise ValueError(
                "Organization context is required for doctor RAG retrieval."
            )

    elif user_role == "patient":
        if user_id != patient_id:
            raise ValueError(
                "Patients can retrieve only their own medical documents."
            )

    else:
        raise ValueError("Unsupported user role for medical retrieval.")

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
    user_role: Annotated[
        str | None,
        InjectedState("user_role"),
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
    Search medical documents using trusted LangGraph state.

    Never accept user, role, organization or patient IDs
    as model-generated tool arguments.
    """

    if user_id is None:
        raise ValueError("Authenticated user context is missing.")

    if user_role is None:
        raise ValueError("Authenticated user role is missing.")

    if patient_id is None:
        raise ValueError("Authorized patient context is missing.")

    return await rag_retrieve(
        query=query,
        user_id=user_id,
        user_role=user_role,
        k=k,
        document_type=None,
        specialty=None,
        organization_id=organization_id,
        patient_id=patient_id,
    )
