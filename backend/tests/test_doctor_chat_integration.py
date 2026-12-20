
"""End-to-end doctor chat integration tests.

Uses the real FastAPI route, DoctorAssistantAgent, LangGraph ToolNode,
RAG tool, PostgreSQL and pgvector. Only the LLM and embedding generation
are deterministic test doubles.
"""

import json
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from langchain_core.messages import AIMessage, ToolMessage
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.tools import rag_tool
from app.models import Role, User
from app.models.appointment import Appointment, AppointmentStatus
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.services.vector_store import VectorStoreService


class FakeDoctorChatModel:
    """Deterministic LLM that calls the actual medical retrieval tool."""

    def __init__(self):
        self.invocation_count = 0
        self.retrieved_results = []

    def bind_tools(self, tools):
        tool_names = {tool.name for tool in tools}
        assert "retrieve_medical_knowledge" in tool_names
        return self

    async def ainvoke(self, messages, config=None):
        self.invocation_count += 1

        # First LLM invocation: request actual RAG tool execution.
        if self.invocation_count == 1:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "retrieve_medical_knowledge",
                        "args": {
                            "query": "Patient cardiology medical history",
                            "k": 10,
                        },
                        "id": "doctor-chat-rag-001",
                        "type": "tool_call",
                    }
                ],
            )

        # Second invocation: inspect the actual ToolNode result.
        tool_messages = [
            message
            for message in messages
            if isinstance(message, ToolMessage)
            and message.name == "retrieve_medical_knowledge"
        ]

        assert tool_messages, "The RAG tool was not executed."

        retrieved_data = json.loads(tool_messages[-1].content)
        self.retrieved_results = retrieved_data["results"]

        filenames = [
            result["filename"]
            for result in self.retrieved_results
        ]

        return AIMessage(
            content=(
                "Reviewed the authorized patient reports: "
                + ", ".join(filenames)
            )
        )


@pytest.mark.asyncio
async def test_doctor_chat_runs_real_agent_and_patient_scoped_rag(
    client,
    db_session,
    doctor,
    patient,
    doctor_headers,
    monkeypatch,
):
    """Verify the complete doctor-chat pipeline and patient isolation."""

    # 1. Bind vector-store database operations to the test transaction.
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

    # 2. Create Patient B in the same organization as Patient A.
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

    # 3. Create a confirmed appointment for the doctor and Patient A.
    appointment = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        organization_id=doctor.organization_id,
        appointment_date=datetime.now().date(),
        appointment_time=datetime.now().time().replace(microsecond=0),
        reason="Integration test consultation",
        status=AppointmentStatus.CONFIRMED,
    )

    db_session.add(appointment)
    await db_session.flush()

    # 4. Create completed reports for both patients.
    document_a = Document(
        uploaded_by_user_id=patient.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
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

    # 5. Insert actual PostgreSQL pgvector records.
    embedding = [1.0] + [0.0] * 1023

    db_session.add_all(
        [
            DocumentChunk(
                document_id=document_a.id,
                chunk_index=0,
                content="Patient A cardiology medical history.",
                token_count=10,
                embedding=embedding,
                meta={},
            ),
            DocumentChunk(
                document_id=document_b.id,
                chunk_index=0,
                content="Patient B cardiology medical history.",
                token_count=10,
                embedding=embedding,
                meta={},
            ),
        ]
    )

    await db_session.flush()

    # 6. Mock embedding generation only.
    #    Keep the actual VectorStoreService and PostgreSQL search.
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

    # 7. Replace only the LLM provider.
    #    The actual DoctorAssistantAgent will still be constructed.
    fake_llm = FakeDoctorChatModel()

    monkeypatch.setattr(
        "app.agents.doctor_agent.create_chat_model",
        lambda **kwargs: fake_llm,
    )

    # 8. Call the actual authenticated FastAPI doctor-chat endpoint.
    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's cardiology reports.",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient.id),
        },
        headers=doctor_headers,
    )

    # 9. Verify the API and SSE response.
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]

    assert "patient_a_cardiology.txt" in response.text
    assert "patient_b_cardiology.txt" not in response.text

    # 10. Verify that the actual LLM workflow executed:
    #     first invocation = tool call
    #     second invocation = final answer
    assert fake_llm.invocation_count == 2

    # 11. Verify actual RAG results contain only Patient A.
    assert len(fake_llm.retrieved_results) == 1

    retrieved_document = fake_llm.retrieved_results[0]

    assert retrieved_document["document_id"] == str(document_a.id)
    assert retrieved_document["filename"] == "patient_a_cardiology.txt"

    assert retrieved_document["content"] == (
        "Patient A cardiology medical history."
    )

    returned_document_ids = {
        result["document_id"]
        for result in fake_llm.retrieved_results
    }

    assert str(document_a.id) in returned_document_ids
    assert str(document_b.id) not in returned_document_ids

    # 12. Verify the response includes the actual document citation.
    assert str(document_a.id) in response.text



@pytest.mark.asyncio
async def test_doctor_chat_rejects_patient_without_eligible_appointment(
    client,
    db_session,
    doctor,
    patient,
    doctor_headers,
    monkeypatch,
):
    """Reject same-organization patients without an eligible appointment."""

    # Create another active patient in the doctor's organization.
    patient_b = User(
        email=f"unauthorized_{uuid.uuid4().hex[:10]}@example.test",
        hashed_password="not-used-in-token-auth-tests",
        full_name="Unauthorized Test Patient",
        role=Role.PATIENT,
        organization_id=patient.organization_id,
        is_active=True,
        is_verified=True,
    )

    db_session.add(patient_b)
    await db_session.flush()

    # The Doctor Assistant must never be initialized for this request.
    agent_factory = MagicMock(
        side_effect=AssertionError(
            "Doctor agent must not initialize for unauthorized patients."
        )
    )

    monkeypatch.setattr(
        "app.api.v1.routes.chat.create_doctor_agent",
        agent_factory,
    )

    # Request access without creating an appointment for Patient B.
    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's medical records.",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient_b.id),
        },
        headers=doctor_headers,
    )

    # Verify authorization rejects the request before agent execution.
    assert response.status_code == 403
    agent_factory.assert_not_called()




@pytest.mark.asyncio
async def test_doctor_chat_rejects_patient_from_another_organization(
    client,
    db_session,
    doctor,
    patient,
    doctor_headers,
    monkeypatch,
):
    """Reject patients belonging to another organization."""

    from app.models.user import Organization

    other_org = Organization(
        name="External Test Organization",
        slug=f"external-test-{uuid.uuid4().hex[:10]}",
        is_active=True,
        settings={},
    )

    db_session.add(other_org)
    await db_session.flush()

    patient_b = User(
        email=f"external_{uuid.uuid4().hex[:10]}@example.test",
        hashed_password="not-used-in-token-auth-tests",
        full_name="External Test Patient",
        role=Role.PATIENT,
        organization_id=other_org.id,
        is_active=True,
        is_verified=True,
    )

    db_session.add(patient_b)
    await db_session.flush()

    agent_factory = MagicMock(
        side_effect=AssertionError(
            "Doctor agent must not initialize for cross-organization access."
        )
    )

    monkeypatch.setattr(
        "app.api.v1.routes.chat.create_doctor_agent",
        agent_factory,
    )

    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's medical records.",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient_b.id),
        },
        headers=doctor_headers,
    )

    assert response.status_code == 404
    agent_factory.assert_not_called()


