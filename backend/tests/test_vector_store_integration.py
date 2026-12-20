import pytest
from unittest.mock import AsyncMock, MagicMock

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.document import Document, DocumentChunk, DocumentStatus
from app.services.vector_store import VectorStoreService

import json

from langchain_core.messages import AIMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

import app.agents.tools.rag_tool as rag_tool
from app.agents.state import AgentState


@pytest.mark.asyncio
async def test_real_postgres_chunk_insertion_and_similarity_search(
    db_session,
    patient,
    monkeypatch,
):
    # Bind the vector search session to the test's outer transaction.
    test_session_factory = async_sessionmaker(
        bind=db_session.bind,
        class_=AsyncSession,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    monkeypatch.setattr(
        "app.services.vector_store.AsyncSessionLocal",
        test_session_factory,
    )

    # Create a real document in PostgreSQL.
    document = Document(
        uploaded_by_user_id=patient.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        filename="cardiology_report.txt",
        original_filename="cardiology_report.txt",
        content_type="text/plain",
        file_size=500,
        storage_path="/app/uploads/cardiology_report.txt",
        status=DocumentStatus.COMPLETED,
        document_type="medical_report",
        specialty="cardiology",
        language="en",
    )

    db_session.add(document)
    await db_session.flush()

    # Two valid, deterministic 1024-dimensional embeddings.
    matching_embedding = [1.0] + [0.0] * 1023
    unrelated_embedding = [0.0, 1.0] + [0.0] * 1022

    service = VectorStoreService()

    service.embedding_service = MagicMock()
    service.embedding_service.embed_documents = AsyncMock(
        return_value=[
            matching_embedding,
            unrelated_embedding,
        ]
    )
    service.embedding_service.embed_query = AsyncMock(
        return_value=matching_embedding
    )

    chunks = [
        {
            "content": "Patient has a history of cardiology-related symptoms.",
            "chunk_index": 0,
            "token_count": 10,
            "metadata": {"section": "medical_history"},
        },
        {
            "content": "Patient has a history of unrelated medical information.",
            "chunk_index": 1,
            "token_count": 10,
            "metadata": {"section": "other_information"},
        },
    ]

    # Insert actual vector records into PostgreSQL.
    inserted_count = await service.add_chunks(
        document_id=document.id,
        chunks=chunks,
        session=db_session,
    )

    assert inserted_count == 2

    # Flush to PostgreSQL without committing the outer test transaction.
    await db_session.flush()

    # Verify actual persisted chunk records.
    result = await db_session.execute(
        select(DocumentChunk).where(
            DocumentChunk.document_id == document.id
        )
    )
    stored_chunks = result.scalars().all()

    assert len(stored_chunks) == 2
    assert stored_chunks[0].embedding is not None
    assert len(stored_chunks[0].embedding) == 1024

    # Perform an actual pgvector cosine similarity search.
    search_results = await service.similarity_search(
        query="What is the patient's cardiology history?",
        k=2,
        document_type="medical_report",
        specialty="cardiology",
        organization_id=patient.organization_id,
        patient_id=patient.id,
    )

    assert len(search_results) == 2

    # The matching vector should rank first.
    assert search_results[0]["content"] == chunks[0]["content"]
    assert search_results[0]["similarity_score"] == pytest.approx(
        1.0,
        abs=0.0001,
    )

    assert search_results[1]["content"] == chunks[1]["content"]
    assert search_results[1]["similarity_score"] == pytest.approx(
        0.0,
        abs=0.0001,
    )

    assert search_results[0]["filename"] == "cardiology_report.txt"
    assert search_results[0]["document_id"] == str(document.id)


import uuid

from app.models import Organization, Role, User


@pytest.mark.asyncio
async def test_similarity_search_excludes_other_org_and_incomplete_documents(
    db_session,
    patient,
    monkeypatch,
):
    test_session_factory = async_sessionmaker(
        bind=db_session.bind,
        class_=AsyncSession,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    monkeypatch.setattr(
        "app.services.vector_store.AsyncSessionLocal",
        test_session_factory,
    )

    # Create a second organization.
    other_org = Organization(
        name="Other Test Hospital",
        slug=f"other-hospital-{uuid.uuid4().hex[:10]}",
        description="Another synthetic organization",
    )
    db_session.add(other_org)
    await db_session.flush()

    # Create three documents:
    # 1. Completed document in the patient's organization.
    # 2. Completed document in another organization.
    # 3. Processing document in the patient's organization.
    documents = [
        # 1. Completed document belonging to the patient's organization.
        Document(
            uploaded_by_user_id=patient.id,
            patient_id=patient.id,
            organization_id=patient.organization_id,
            filename="allowed_report.txt",
            original_filename="allowed_report.txt",
            content_type="text/plain",
            file_size=100,
            storage_path="/app/uploads/allowed_report.txt",
            status=DocumentStatus.COMPLETED,
            document_type="medical_report",
            specialty="cardiology",
            language="en",
        ),

        # 2. Completed document belonging to another organization.
        Document(
            uploaded_by_user_id=patient.id,
            patient_id=patient.id,
            organization_id=other_org.id,
            filename="other_org_report.txt",
            original_filename="other_org_report.txt",
            content_type="text/plain",
            file_size=100,
            storage_path="/app/uploads/other_org_report.txt",
            status=DocumentStatus.COMPLETED,
            document_type="medical_report",
            specialty="cardiology",
            language="en",
        ),

        # 3. Processing document in the patient's organization.
        Document(
            uploaded_by_user_id=patient.id,
            patient_id=patient.id,
            organization_id=patient.organization_id,
            filename="processing_report.txt",
            original_filename="processing_report.txt",
            content_type="text/plain",
            file_size=100,
            storage_path="/app/uploads/processing_report.txt",
            status=DocumentStatus.PROCESSING,
            document_type="medical_report",
            specialty="cardiology",
            language="en",
        ),
    ]

    db_session.add_all(documents)
    await db_session.flush()

    embedding = [1.0] + [0.0] * 1023

    for index, document in enumerate(documents):
        db_session.add(
            DocumentChunk(
                document_id=document.id,
                chunk_index=0,
                content=f"Synthetic medical report number {index}",
                token_count=10,
                embedding=embedding,
                meta={},
            )
        )

    await db_session.flush()

    service = VectorStoreService()
    service.embedding_service = MagicMock()
    service.embedding_service.embed_query = AsyncMock(
        return_value=embedding
    )

    results = await service.similarity_search(
        query="Find cardiology medical information",
        k=10,
        document_type="medical_report",
        specialty="cardiology",
        organization_id=patient.organization_id,
        patient_id=patient.id,
    )

    assert len(results) == 1

    assert results[0]["document_id"] == str(documents[0].id)
    assert results[0]["filename"] == "allowed_report.txt"

    returned_document_ids = {
        result["document_id"] for result in results
    }

    assert str(documents[1].id) not in returned_document_ids
    assert str(documents[2].id) not in returned_document_ids


@pytest.mark.asyncio
async def test_similarity_search_prevents_cross_patient_access(
    db_session,
    patient,
    monkeypatch,
):
    # Bind vector search to the test transaction.
    test_session_factory = async_sessionmaker(
        bind=db_session.bind,
        class_=AsyncSession,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    monkeypatch.setattr(
        "app.services.vector_store.AsyncSessionLocal",
        test_session_factory,
    )

    # Create Patient B in the SAME organization as Patient A.
    patient_b = User(
        email=f"patient_b_{uuid.uuid4().hex[:10]}@example.test",
        hashed_password="not-used-in-token-auth-tests",
        full_name="Test Patient B",
        role=Role.PATIENT,
        organization_id=patient.organization_id,
        is_active=True,
        is_verified=True,
    )

    db_session.add(patient_b)
    await db_session.flush()

    # Create one completed document for each patient.
    patient_a_document = Document(
        uploaded_by_user_id=patient.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        filename="patient_a_report.txt",
        original_filename="patient_a_report.txt",
        content_type="text/plain",
        file_size=100,
        storage_path="/app/uploads/patient_a_report.txt",
        status=DocumentStatus.COMPLETED,
        document_type="medical_report",
        specialty="cardiology",
        language="en",
    )

    patient_b_document = Document(
        uploaded_by_user_id=patient_b.id,
        patient_id=patient_b.id,
        organization_id=patient.organization_id,
        filename="patient_b_report.txt",
        original_filename="patient_b_report.txt",
        content_type="text/plain",
        file_size=100,
        storage_path="/app/uploads/patient_b_report.txt",
        status=DocumentStatus.COMPLETED,
        document_type="medical_report",
        specialty="cardiology",
        language="en",
    )

    db_session.add_all([
        patient_a_document,
        patient_b_document,
    ])
    await db_session.flush()

    # Insert actual PostgreSQL vector records.
    embedding = [1.0] + [0.0] * 1023

    db_session.add_all([
        DocumentChunk(
            document_id=patient_a_document.id,
            chunk_index=0,
            content="Patient A cardiology medical history.",
            token_count=10,
            embedding=embedding,
            meta={},
        ),
        DocumentChunk(
            document_id=patient_b_document.id,
            chunk_index=0,
            content="Patient B cardiology medical history.",
            token_count=10,
            embedding=embedding,
            meta={},
        ),
    ])

    await db_session.flush()

    # Configure the query embedding.
    service = VectorStoreService()
    service.embedding_service = MagicMock()
    service.embedding_service.embed_query = AsyncMock(
        return_value=embedding
    )

    # Search strictly within Patient A's scope.
    results = await service.similarity_search(
        query="Find cardiology medical history",
        k=10,
        document_type="medical_report",
        specialty="cardiology",
        organization_id=patient.organization_id,
        patient_id=patient.id,
    )

    # Patient A must receive only Patient A's document.
    assert len(results) == 1

    assert results[0]["document_id"] == str(
        patient_a_document.id
    )

    assert results[0]["filename"] == "patient_a_report.txt"

    returned_document_ids = {
        result["document_id"] for result in results
    }

    assert str(patient_a_document.id) in returned_document_ids
    assert str(patient_b_document.id) not in returned_document_ids



@pytest.mark.asyncio
async def test_real_rag_tool_retrieves_only_authorized_patient_documents(
    db_session,
    patient,
    monkeypatch,
):
    """Verify the real RAG tool retrieves only the trusted patient's documents."""

    # Use the current test transaction for the vector-store session.
    test_session_factory = async_sessionmaker(
        bind=db_session.bind,
        class_=AsyncSession,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    monkeypatch.setattr(
        "app.services.vector_store.AsyncSessionLocal",
        test_session_factory,
    )

    # Patient A is the existing patient fixture.
    patient_a = patient

    # Create Patient B in the same organization.
    patient_b = User(
        email=f"patient_b_{uuid.uuid4().hex[:10]}@example.test",
        hashed_password="not-used-in-token-auth-tests",
        full_name="Test Patient B",
        role=Role.PATIENT,
        organization_id=patient_a.organization_id,
        is_active=True,
        is_verified=True,
    )

    db_session.add(patient_b)
    await db_session.flush()

    # Create one completed medical report for each patient.
    document_a = Document(
        uploaded_by_user_id=patient_a.id,
        patient_id=patient_a.id,
        organization_id=patient_a.organization_id,
        filename="patient_a_cardiology.txt",
        original_filename="patient_a_cardiology.txt",
        content_type="text/plain",
        file_size=100,
        storage_path="/app/uploads/patient_a_cardiology.txt",
        status=DocumentStatus.COMPLETED,
        document_type="medical_report",
        specialty="cardiology",
        language="en",
    )

    document_b = Document(
        uploaded_by_user_id=patient_b.id,
        patient_id=patient_b.id,
        organization_id=patient_b.organization_id,
        filename="patient_b_cardiology.txt",
        original_filename="patient_b_cardiology.txt",
        content_type="text/plain",
        file_size=100,
        storage_path="/app/uploads/patient_b_cardiology.txt",
        status=DocumentStatus.COMPLETED,
        document_type="medical_report",
        specialty="cardiology",
        language="en",
    )

    db_session.add_all([document_a, document_b])
    await db_session.flush()

    # Insert actual PostgreSQL vector records.
    embedding = [1.0] + [0.0] * 1023

    db_session.add_all([
        DocumentChunk(
            document_id=document_a.id,
            chunk_index=0,
            content="Patient A has a history of cardiology symptoms.",
            token_count=10,
            embedding=embedding,
            meta={},
        ),
        DocumentChunk(
            document_id=document_b.id,
            chunk_index=0,
            content="Patient B has a different cardiology history.",
            token_count=10,
            embedding=embedding,
            meta={},
        ),
    ])

    await db_session.flush()

    # Mock embedding generation, but retain the real vector search.
    vector_store = VectorStoreService()
    vector_store.embedding_service = MagicMock()
    vector_store.embedding_service.embed_query = AsyncMock(
        return_value=embedding
    )

    monkeypatch.setattr(
        rag_tool,
        "VectorStoreService",
        lambda: vector_store,
    )

    # Build a graph containing the actual RAG tool.
    builder = StateGraph(AgentState)
    builder.add_node(
        "tools",
        ToolNode([rag_tool.retrieve_medical_knowledge]),
    )
    builder.set_entry_point("tools")
    builder.add_edge("tools", END)

    graph = builder.compile()

    # The LLM supplies only query and k.
    ai_message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "retrieve_medical_knowledge",
                "args": {
                    "query": "Find cardiology history",
                    "k": 10,
                },
                "id": "patient-scope-test-1",
                "type": "tool_call",
            }
        ],
    )

    # Patient A's identity comes from trusted graph state.
    result = await graph.ainvoke({
        "messages": [ai_message],
        "user_id": uuid.uuid4(),
        "user_role": "doctor",
        "organization_id": patient_a.organization_id,
        "patient_id": patient_a.id,
    })

    tool_message = result["messages"][-1]

    assert tool_message.name == "retrieve_medical_knowledge"
    assert tool_message.status == "success"

    retrieved_data = json.loads(tool_message.content)

    assert retrieved_data["count"] == 1
    assert len(retrieved_data["results"]) == 1

    retrieved_document = retrieved_data["results"][0]

    assert retrieved_document["document_id"] == str(document_a.id)
    assert retrieved_document["filename"] == "patient_a_cardiology.txt"
    assert (
        retrieved_document["content"]
        == "Patient A has a history of cardiology symptoms."
    )

    # Patient B's report must never appear in Patient A's results.
    returned_document_ids = {
        item["document_id"]
        for item in retrieved_data["results"]
    }

    assert str(document_a.id) in returned_document_ids
    assert str(document_b.id) not in returned_document_ids
