"""Chat endpoint tests."""

import pytest
from httpx import AsyncClient, ASGITransport
from uuid import uuid4

from app.main import app
from datetime import datetime,timezone
from types import SimpleNamespace

from sqlalchemy import func, select

from app.models import Organization, Role, User
from app.models.organization_membership import OrganizationMembership
from app.models.patient_assignment import PatientAssignment
from app.models.conversation import Conversation
from conftest import create_test_user, make_auth_headers


@pytest.mark.asyncio
async def test_chat_non_streaming():
    """Test non-streaming chat endpoint."""
    email = f"test_{uuid4().hex[:8]}@example.com"
    password = "securepassword123"

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as client:
        # Register and login
        await client.post("/api/v1/auth/register", json={"email": email, "password": password})
        login_resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
        token = login_resp.json()["access_token"]

        # Chat
        headers = {"Authorization": f"Bearer {token}"}
        response = await client.post(
            "/api/v1/chat",
            json={"message": "Hello, I have a question about diabetes", "stream": False},
            headers=headers,
        )

    assert response.status_code == 200
    data = response.json()
    assert "conversation_id" in data
    assert "message_id" in data
    assert "content" in data
    assert data["role"] == "assistant"


@pytest.mark.asyncio
async def test_chat_streaming():
    """Test streaming chat endpoint."""
    email = f"test_{uuid4().hex[:8]}@example.com"
    password = "securepassword123"

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as client:
        await client.post("/api/v1/auth/register", json={"email": email, "password": password})
        login_resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
        token = login_resp.json()["access_token"]

        headers = {"Authorization": f"Bearer {token}"}
        response = await client.post(
            "/api/v1/chat/stream",
            json={"message": "Hello", "stream": True},
            headers=headers,
        )

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/event-stream; charset=utf-8"

    # Check SSE format
    content = response.text
    assert "data:" in content
    assert "type" in content


@pytest.mark.asyncio
async def test_anonymous_chat():
    """Test anonymous chat endpoint."""
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/chat/stream/anonymous",
            json={"message": "Hello, anonymous"},
        )

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/event-stream; charset=utf-8"


class FakeDoctorAgent:
    """Avoid external LLM calls while testing the API boundary."""

    def __init__(self):
        self.received_context = None

    async def astream(self, **kwargs):
        self.received_context = kwargs

        yield SimpleNamespace(
            type="text",
            content="Patient report reviewed.",
            metadata={},
        )

        yield SimpleNamespace(
            type="done",
            content="Patient report reviewed.",
            metadata={
                "citations": [],
                "iterations": 1,
                "tool_calls": 0,
            },
        )

@pytest.mark.asyncio
async def test_doctor_cannot_access_patient_from_another_organization(
    client,
    db_session,
    doctor,
    doctor_headers,
):
    other_org = Organization(
        name="Other Test Hospital",
        slug=f"other-hospital-{uuid4().hex[:10]}",
        description="Separate synthetic organization",
    )
    db_session.add(other_org)
    await db_session.flush()

    other_patient = await create_test_user(
        db_session,
        Role.PATIENT,
        other_org.id,
    )

    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's report",
            "agent_type": "doctor_assistant",
            "patient_id": str(other_patient.id),
        },
        headers=doctor_headers,
    )

    assert response.status_code == 404

    conversation_count = await db_session.scalar(
        select(func.count())
        .select_from(Conversation)
        .where(Conversation.user_id == doctor.id)
    )
    assert conversation_count == 0


@pytest.mark.asyncio
async def test_doctor_assistant_requires_patient_id(
    client,
    doctor_headers,
):
    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's report",
            "agent_type": "doctor_assistant",
        },
        headers=doctor_headers,
    )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_patient_cannot_use_doctor_assistant(
    client,
    patient_headers,
    patient,
):
    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's report",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient.id),
        },
        headers=patient_headers,
    )

    assert response.status_code == 403

async def create_patient_assignment(
    db_session,
    doctor,
    patient,
    assigned_by_user_id,
    status="active",
):
    assignment = PatientAssignment(
        organization_id=doctor.organization_id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        assigned_by_user_id=assigned_by_user_id,
        department_id=None,
        status=status,
        ended_at=(
            datetime.now(timezone.utc)
            if status == "ended"
            else None
        ),
    )

    db_session.add(assignment)
    await db_session.flush()
    return assignment


@pytest.mark.asyncio
async def test_doctor_can_access_assigned_patient(
    client,
    db_session,
    doctor,
    patient,
    hospital_admin,
    doctor_headers,
    monkeypatch,
):
    """A doctor can access a patient with an active assignment."""

    await create_patient_assignment(
        db_session,
        doctor,
        patient,
        assigned_by_user_id=hospital_admin.id,
        status="active",
    )

    fake_agent = FakeDoctorAgent()

    monkeypatch.setattr(
        "app.api.v1.routes.chat.create_doctor_agent",
        lambda: fake_agent,
    )

    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Summarize this patient's medical history",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient.id),
        },
        headers=doctor_headers,
    )

    assert response.status_code == 200
    assert "Patient report reviewed." in response.text
    assert fake_agent.received_context is not None

    assert fake_agent.received_context["user_id"] == doctor.id
    assert fake_agent.received_context["patient_id"] == patient.id


@pytest.mark.asyncio
@pytest.mark.parametrize("assignment_status", ["revoked", "ended"])
async def test_doctor_cannot_access_patient_without_active_assignment(
    client,
    db_session,
    doctor,
    patient,
    hospital_admin,
    doctor_headers,
    assignment_status,
):
    """Revoked and ended assignments must not authorize doctor access."""

    await create_patient_assignment(
        db_session,
        doctor,
        patient,
        assigned_by_user_id=hospital_admin.id,
        status=assignment_status,
    )

    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's report",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient.id),
        },
        headers=doctor_headers,
    )

    assert response.status_code == 404

    conversation_count = await db_session.scalar(
        select(func.count())
        .select_from(Conversation)
        .where(Conversation.user_id == doctor.id)
    )

    assert conversation_count == 0


@pytest.mark.asyncio
async def test_doctor_cannot_access_patient_assigned_to_another_doctor(
    client,
    db_session,
    doctor,
    patient,
    hospital_admin,
    doctor_headers,
):
    """A doctor cannot access a patient assigned to a different doctor."""

    other_doctor = await create_test_user(
        db_session,
        Role.DOCTOR,
        doctor.organization_id,
    )

    # The second doctor must also have an active hospital membership.
    db_session.add(
        OrganizationMembership(
            organization_id=doctor.organization_id,
            user_id=other_doctor.id,
            role="doctor",
            is_active=True,
        )
    )
    await db_session.flush()

    await create_patient_assignment(
        db_session,
        other_doctor,
        patient,
        assigned_by_user_id=hospital_admin.id,
        status="active",
    )

    response = await client.post(
        "/api/v1/chat/stream",
        json={
            "message": "Review this patient's report",
            "agent_type": "doctor_assistant",
            "patient_id": str(patient.id),
        },
        headers=doctor_headers,
    )

    assert response.status_code == 404

    conversation_count = await db_session.scalar(
        select(func.count())
        .select_from(Conversation)
        .where(Conversation.user_id == doctor.id)
    )

    assert conversation_count == 0
