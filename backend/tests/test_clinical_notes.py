
"""Clinical note endpoint tests."""

from datetime import date, time, timedelta
from uuid import uuid4,UUID

import pytest

from app.models.appointment import Appointment
from app.models.clinical_note import ClinicalNote, ClinicalNoteType
from app.models.user import Role, User
from app.security.auth import create_access_token
from app.models.patient_assignment import PatientAssignment


def headers_for(user):
    token = create_access_token(
        user_id=user.id,
        email=user.email,
        role=user.role,
        organization_id=user.organization_id,
    )

    organization_id = user.organization_id or UUID(int=0)

    return {
        "Authorization": f"Bearer {token}",
        "X-Organization-ID": str(organization_id),
    }


async def assign_patient_to_doctor(db_session, patient, doctor):
    assignment = PatientAssignment(
        organization_id=doctor.organization_id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        assigned_by_user_id=doctor.id,
        status="active",
    )

    db_session.add(assignment)
    await db_session.flush()

    return assignment


def clinical_note_payload(patient_id, content="Patient is recovering well"):
    return {
        "patient_id": str(patient_id),
        "note_type": ClinicalNoteType.PROGRESS.value,
        "content": content,
    }


@pytest.mark.asyncio
async def test_doctor_can_create_clinical_note(
    client, db_session, doctor, patient
):
    await assign_patient_to_doctor(db_session, patient, doctor)

    response = await client.post(
        "/api/v1/clinical-notes",
        json=clinical_note_payload(patient.id),
        headers=headers_for(doctor),
    )
    print("STATUS:", response.status_code)
    print("RESPONSE:", response.text)

    assert response.status_code == 201

    data = response.json()

    assert data["patient_id"] == str(patient.id)
    assert data["doctor_id"] == str(doctor.id)
    assert data["organization_id"] == str(doctor.organization_id)
    assert data["patient_name"] == patient.full_name
    assert data["doctor_name"] == doctor.full_name
    assert data["note_type"] == "progress"
    assert data["content"] == "Patient is recovering well"


@pytest.mark.asyncio
async def test_patient_cannot_create_clinical_note(
    client, patient_headers, patient
):
    response = await client.post(
        "/api/v1/clinical-notes",
        json=clinical_note_payload(patient.id),
        headers=patient_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_hospital_admin_cannot_create_clinical_note(
    client, hospital_admin_headers, patient
):
    response = await client.post(
        "/api/v1/clinical-notes",
        json=clinical_note_payload(patient.id),
        headers=hospital_admin_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_doctor_cannot_create_note_for_unassigned_patient(
    client, doctor, patient
):
    response = await client.post(
        "/api/v1/clinical-notes",
        json=clinical_note_payload(patient.id),
        headers=headers_for(doctor),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Patient not found"


@pytest.mark.asyncio
async def test_doctor_cannot_create_note_with_empty_content(
    client, db_session, doctor, patient
):
    await assign_patient_to_doctor(db_session, patient, doctor)

    response = await client.post(
        "/api/v1/clinical-notes",
        json=clinical_note_payload(patient.id, "   "),
        headers=headers_for(doctor),
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_doctor_cannot_create_note_with_invalid_type(
    client, db_session, doctor, patient
):
    await assign_patient_to_doctor(db_session, patient, doctor)

    payload = clinical_note_payload(patient.id)
    payload["note_type"] = "invalid_type"

    response = await client.post(
        "/api/v1/clinical-notes",
        json=payload,
        headers=headers_for(doctor),
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_doctor_can_list_clinical_notes(
    client, db_session, doctor, patient
):
    await assign_patient_to_doctor(db_session, patient, doctor)

    create_response = await client.post(
        "/api/v1/clinical-notes",
        json=clinical_note_payload(patient.id),
        headers=headers_for(doctor),
    )
    assert create_response.status_code == 201

    response = await client.get(
        "/api/v1/clinical-notes",
        headers=headers_for(doctor),
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["patient_id"] == str(patient.id)


@pytest.mark.asyncio
async def test_doctor_can_filter_notes_by_patient(
    client, db_session, doctor, patient
):
    await assign_patient_to_doctor(db_session, patient, doctor)

    await client.post(
        "/api/v1/clinical-notes",
        json=clinical_note_payload(patient.id),
        headers=headers_for(doctor),
    )

    response = await client.get(
        f"/api/v1/clinical-notes?patient_id={patient.id}",
        headers=headers_for(doctor),
    )

    assert response.status_code == 200
    assert all(
        item["patient_id"] == str(patient.id)
        for item in response.json()
    )
    assert len(response.json()) == 1


@pytest.mark.asyncio
async def test_doctor_cannot_filter_notes_for_unassigned_patient(
    client, doctor, patient
):
    response = await client.get(
        f"/api/v1/clinical-notes?patient_id={patient.id}",
        headers=headers_for(doctor),
    )

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_doctor_can_paginate_clinical_notes(
    client, db_session, doctor, patient
):
    await assign_patient_to_doctor(db_session, patient, doctor)

    for index in range(3):
        response = await client.post(
            "/api/v1/clinical-notes",
            json=clinical_note_payload(
                patient.id,
                f"Synthetic clinical note {index}",
            ),
            headers=headers_for(doctor),
        )
        assert response.status_code == 201

    response = await client.get(
        "/api/v1/clinical-notes?skip=0&limit=2",
        headers=headers_for(doctor),
    )

    assert response.status_code == 200
    assert len(response.json()) == 2

    next_response = await client.get(
        "/api/v1/clinical-notes?skip=2&limit=2",
        headers=headers_for(doctor),
    )

    assert next_response.status_code == 200
    assert len(next_response.json()) == 1


@pytest.mark.asyncio
async def test_patient_cannot_list_clinical_notes(
    client, patient_headers
):
    response = await client.get(
        "/api/v1/clinical-notes",
        headers=patient_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_doctor_without_organization_cannot_access_notes(
    client, db_session
):
    doctor = User(
        email=f"doctor_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used",
        full_name="Doctor Without Organization",
        role=Role.DOCTOR,
        organization_id=None,
        is_active=True,
        is_verified=True,
    )
    db_session.add(doctor)
    await db_session.flush()

    response = await client.get(
        "/api/v1/clinical-notes",
        headers=headers_for(doctor),
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_doctor_only_sees_own_clinical_notes(
    client, db_session, doctor, patient, organization
):
    await assign_patient_to_doctor(db_session, patient, doctor)

    other_doctor = User(
        email=f"other_doctor_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used",
        full_name="Another Doctor",
        role=Role.DOCTOR,
        organization_id=organization.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(other_doctor)
    await db_session.flush()

    other_note = ClinicalNote(
        patient_id=patient.id,
        doctor_id=other_doctor.id,
        organization_id=organization.id,
        note_type=ClinicalNoteType.PROGRESS,
        content="Note belonging to another doctor",
    )
    db_session.add(other_note)
    await db_session.flush()

    response = await client.get(
        "/api/v1/clinical-notes",
        headers=headers_for(doctor),
    )

    assert response.status_code == 200

    contents = [
        item["content"] for item in response.json()
    ]

    assert "Note belonging to another doctor" not in contents
