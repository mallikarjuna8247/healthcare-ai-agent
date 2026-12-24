
"""End-to-end doctor chat integration tests.

Uses the real FastAPI route, DoctorAssistantAgent, LangGraph ToolNode,
RAG tool, PostgreSQL and pgvector. Only the LLM and embedding generation
are deterministic test doubles.
"""

import json
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime, timezone
from sqlalchemy import select

import pytest

from langchain_core.messages import AIMessage, ToolMessage
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents.tools import rag_tool
from app.models import Role, User
from app.models.organization_membership import OrganizationMembership
from app.models.patient_assignment import PatientAssignment
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.services.vector_store import VectorStoreService
from app.models.user import User, Role
from app.models.user import User, Role, Organization
from app.models.organization_membership import OrganizationMembership
from app.models.patient_assignment import PatientAssignment
from unittest.mock import MagicMock
import uuid
import pytest

async def set_membership_active(
    db_session,
    user,
    organization_id,
    is_active,
):
    membership = await db_session.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user.id,
        )
    )

    assert membership is not None, (
        f"Membership not found for user {user.id}"
    )

    membership.is_active = is_active

    await db_session.flush()

    return membership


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


async def set_membership_active(
    db_session,
    user,
    organization_id,
    is_active,
):
    membership = await db_session.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user.id,
        )
    )

    assert membership is not None, (
        f"Membership not found for user {user.id}"
    )

    membership.is_active = is_active
    await db_session.flush()
    return membership

@pytest.mark.asyncio
async def test_doctor_chat_runs_real_agent_and_patient_scoped_rag(
    client,
    db_session,
    doctor,
    patient,
    hospital_admin,
    doctor_headers,
    monkeypatch,
):
    """Verify the complete doctor-chat pipeline and patient isolation."""

    # 1. Bind vector-store and doctor-agent database operations
    #    to the same isolated test transaction.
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

    monkeypatch.setattr(
        "app.agents.doctor_agent.AsyncSessionLocal",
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


    # 4. Create an active doctor-patient assignment.
    assignment = PatientAssignment(
        organization_id=doctor.organization_id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        assigned_by_user_id=hospital_admin.id,
        status="active",
    )

    db_session.add(assignment)
    await db_session.flush()

    # 5. Create completed reports for both patients.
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

    # 6. Insert actual PostgreSQL pgvector records.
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

    # 7. Mock embedding generation only.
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

    # 8. Replace only the LLM provider.
    #    The actual DoctorAssistantAgent will still be constructed.
    fake_llm = FakeDoctorChatModel()

    monkeypatch.setattr(
        "app.agents.doctor_agent.create_chat_model",
        lambda **kwargs: fake_llm,
    )

    # 9. Call the actual authenticated FastAPI doctor-chat endpoint.
    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's cardiology reports.",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient.id),
        },
        headers={
            **doctor_headers,
            "X-Organization-ID": str(doctor.organization_id),
        },
    )

    # 10. Verify the API and SSE response.
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]

    assert "patient_a_cardiology.txt" in response.text
    assert "patient_b_cardiology.txt" not in response.text

    # 11. Verify that the actual LLM workflow executed:
    #     first invocation = tool call
    #     second invocation = final answer.
    assert fake_llm.invocation_count == 2

    # 12. Verify actual RAG results contain only Patient A.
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

    # 13. Verify the response includes the actual document citation.
    assert str(document_a.id) in response.text




@pytest.mark.asyncio
async def test_doctor_chat_rejects_patient_from_another_organization(
    client,
    db_session,
    doctor,
    patient,
    doctor_headers,
    monkeypatch,
):
    """Reject doctors attempting to access patients from another organization."""

    from app.models.user import Organization

    # ---------------------------------------------------------
    # 1. Create another organization
    # ---------------------------------------------------------

    other_org = Organization(
        name="External Test Organization",
        slug=f"external-test-{uuid.uuid4().hex[:10]}",
        is_active=True,
        settings={},
    )

    db_session.add(other_org)
    await db_session.flush()

    # ---------------------------------------------------------
    # 2. Create a patient belonging to the other organization
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # 3. Create active organization memberships
    # ---------------------------------------------------------

    db_session.add(
        OrganizationMembership(
            organization_id=other_org.id,
            user_id=patient_b.id,
            role="patient",
            is_active=True,
        )
    )

    await db_session.flush()

    # ---------------------------------------------------------
    # 4. Ensure doctor agent is never initialized
    # ---------------------------------------------------------

    agent_factory = MagicMock(
        side_effect=AssertionError(
            "Doctor agent must not initialize for cross-organization access."
        )
    )

    monkeypatch.setattr(
        "app.api.v1.routes.chat.create_doctor_agent",
        agent_factory,
    )

    # ---------------------------------------------------------
    # 5. Send request using the doctor's organization
    # ---------------------------------------------------------

    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's medical records.",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient_b.id),
        },
        headers={
            **doctor_headers,
            "X-Organization-ID": str(doctor.organization_id),
        },
    )

    # ---------------------------------------------------------
    # 6. Verify cross-organization access is rejected
    # ---------------------------------------------------------

    assert response.status_code == 404

    agent_factory.assert_not_called()




@pytest.mark.asyncio
async def test_doctor_chat_rejects_unassigned_patient(
    client,
    db_session,
    doctor,
    patient,
    doctor_headers,
    monkeypatch,
):
    """Reject same-organization patients without an active assignment."""

    # ---------------------------------------------------------
    # 1. Create another active patient in the doctor's hospital
    # ---------------------------------------------------------

    patient_b = User(
        email=f"unauthorized_{uuid.uuid4().hex[:10]}@example.test",
        hashed_password="not-used-in-token-auth-tests",
        full_name="Unauthorized Test Patient",
        role=Role.PATIENT,
        organization_id=doctor.organization_id,
        is_active=True,
        is_verified=True,
    )

    db_session.add(patient_b)
    await db_session.flush()

    # ---------------------------------------------------------
    # 2. Create active hospital memberships
    # ---------------------------------------------------------

    db_session.add(
        OrganizationMembership(
            organization_id=doctor.organization_id,
            user_id=patient_b.id,
            role="patient",
            is_active=True,
        )
    )

    await db_session.flush()

    # ---------------------------------------------------------
    # 3. Mock the doctor agent
    # ---------------------------------------------------------

    # The doctor agent must never initialize because this
    # patient has no active assignment to this doctor.

    agent_factory = MagicMock(
        side_effect=AssertionError(
            "Doctor agent must not initialize for unauthorized patients."
        )
    )

    monkeypatch.setattr(
        "app.api.v1.routes.chat.create_doctor_agent",
        agent_factory,
    )

    # ---------------------------------------------------------
    # 4. Send the doctor chat request
    # ---------------------------------------------------------

    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's medical records.",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient_b.id),
        },
        headers={
            **doctor_headers,
            "X-Organization-ID": str(doctor.organization_id),
        },
    )

    # ---------------------------------------------------------
    # 5. Verify authorization rejection
    # ---------------------------------------------------------

    assert response.status_code == 404

    # Doctor agent must not be initialized for unauthorized access.
    agent_factory.assert_not_called()



@pytest.mark.asyncio
async def test_doctor_chat_rejects_inactive_doctor_membership(
    client,
    db_session,
    doctor,
    patient,
    doctor_headers,
    monkeypatch,
):
    """Reject doctors whose hospital membership is inactive."""

    # ---------------------------------------------------------
    # 1. Create an inactive doctor membership
    # ---------------------------------------------------------

    await set_membership_active(
        db_session=db_session,
        user=doctor,
        organization_id=doctor.organization_id,
        is_active=False,
    )

    # ---------------------------------------------------------
    # 2. Mock the doctor agent
    # ---------------------------------------------------------

    # The agent must never initialize because the doctor
    # does not have an active hospital membership.

    agent_factory = MagicMock(
        side_effect=AssertionError(
            "Doctor agent must not initialize for inactive memberships."
        )
    )

    monkeypatch.setattr(
        "app.api.v1.routes.chat.create_doctor_agent",
        agent_factory,
    )

    # ---------------------------------------------------------
    # 3. Send the doctor chat request
    # ---------------------------------------------------------

    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's medical records.",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient.id),
        },
        headers={
            **doctor_headers,
            "X-Organization-ID": str(doctor.organization_id),
        },
    )

    # ---------------------------------------------------------
    # 4. Verify authorization rejection
    # ---------------------------------------------------------

    assert response.status_code == 403

    assert "active membership" in response.json()["detail"].lower()

    # Doctor agent must never initialize.
    agent_factory.assert_not_called()



@pytest.mark.asyncio
async def test_doctor_chat_rejects_inactive_patient_membership(
    client,
    db_session,
    doctor,
    patient,
    hospital_admin,
    doctor_headers,
    monkeypatch,
):
    """Reject access when the patient's hospital membership is inactive."""

    # ---------------------------------------------------------
    # 1. Create active doctor membership
    # ---------------------------------------------------------

    await set_membership_active(
        db_session=db_session,
        user=patient,
        organization_id=doctor.organization_id,
        is_active=False,
    )

    # ---------------------------------------------------------
    # 3. Create an active patient assignment
    # ---------------------------------------------------------

    assignment = PatientAssignment(
        organization_id=doctor.organization_id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        assigned_by_user_id=hospital_admin.id,
        department_id=None,
        status="active",
    )

    db_session.add(assignment)
    await db_session.flush()

    # ---------------------------------------------------------
    # 4. Mock the doctor agent
    # ---------------------------------------------------------

    agent_factory = MagicMock(
        side_effect=AssertionError(
            "Doctor agent must not initialize for an inactive patient membership."
        )
    )

    monkeypatch.setattr(
        "app.api.v1.routes.chat.create_doctor_agent",
        agent_factory,
    )

    # ---------------------------------------------------------
    # 5. Send doctor chat request
    # ---------------------------------------------------------

    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's medical records.",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient.id),
        },
        headers={
            **doctor_headers,
            "X-Organization-ID": str(doctor.organization_id),
        },
    )

    # ---------------------------------------------------------
    # 6. Verify authorization rejection
    # ---------------------------------------------------------

    assert response.status_code == 404

    agent_factory.assert_not_called()




@pytest.mark.asyncio
async def test_doctor_chat_rejects_revoked_patient_assignment(
    client,
    db_session,
    doctor,
    patient,
    hospital_admin,
    doctor_headers,
    monkeypatch,
):
    """Reject access when the doctor-patient assignment is revoked."""

    # ---------------------------------------------------------
    # 1. Create active doctor and patient memberships
    # ---------------------------------------------------------

    # 2. Create a revoked patient assignment

    assignment = PatientAssignment(
        organization_id=doctor.organization_id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        assigned_by_user_id=hospital_admin.id,
        department_id=None,
        status="revoked",
    )

    db_session.add(assignment)
    await db_session.flush()

    # ---------------------------------------------------------
    # 2. Create a revoked patient assignment
    # ---------------------------------------------------------

    assignment = PatientAssignment(
        organization_id=doctor.organization_id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        assigned_by_user_id=hospital_admin.id,
        department_id=None,
        status="revoked",
    )

    db_session.add(assignment)
    await db_session.flush()

    # ---------------------------------------------------------
    # 3. Mock doctor agent
    # ---------------------------------------------------------

    agent_factory = MagicMock(
        side_effect=AssertionError(
            "Doctor agent must not initialize for revoked assignments."
        )
    )

    monkeypatch.setattr(
        "app.api.v1.routes.chat.create_doctor_agent",
        agent_factory,
    )

    # ---------------------------------------------------------
    # 4. Send doctor chat request
    # ---------------------------------------------------------

    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's medical records.",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient.id),
        },
        headers={
            **doctor_headers,
            "X-Organization-ID": str(doctor.organization_id),
        },
    )

    # ---------------------------------------------------------
    # 5. Verify authorization rejection
    # ---------------------------------------------------------

    assert response.status_code == 404

    agent_factory.assert_not_called()




@pytest.mark.asyncio
async def test_doctor_chat_rejects_ended_patient_assignment(
    client,
    db_session,
    doctor,
    patient,
    hospital_admin,
    doctor_headers,
    monkeypatch,
):
    """Reject access when the doctor-patient assignment has ended."""

    # ---------------------------------------------------------
    # 1. Create active doctor and patient memberships
    # ---------------------------------------------------------

    assignment = PatientAssignment(
        organization_id=doctor.organization_id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        assigned_by_user_id=hospital_admin.id,
        department_id=None,
        status="revoked",
    )

    db_session.add(assignment)
    await db_session.flush()

    # ---------------------------------------------------------
    # 2. Create an ended patient assignment
    # ---------------------------------------------------------

    assignment = PatientAssignment(
        organization_id=doctor.organization_id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        assigned_by_user_id=hospital_admin.id,
        department_id=None,
        status="ended",
        ended_at=datetime.now(timezone.utc),
    )

    db_session.add(assignment)
    await db_session.flush()

    # ---------------------------------------------------------
    # 3. Mock doctor agent
    # ---------------------------------------------------------

    agent_factory = MagicMock(
        side_effect=AssertionError(
            "Doctor agent must not initialize for ended assignments."
        )
    )

    monkeypatch.setattr(
        "app.api.v1.routes.chat.create_doctor_agent",
        agent_factory,
    )

    # ---------------------------------------------------------
    # 4. Send doctor chat request
    # ---------------------------------------------------------

    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's medical records.",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient.id),
        },
        headers={
            **doctor_headers,
            "X-Organization-ID": str(doctor.organization_id),
        },
    )

    # ---------------------------------------------------------
    # 5. Verify authorization rejection
    # ---------------------------------------------------------

    assert response.status_code == 404

    agent_factory.assert_not_called()






