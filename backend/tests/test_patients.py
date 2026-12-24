
"""Patient information endpoint tests."""

from datetime import date, time, timedelta
from uuid import uuid4

import pytest

from app.models.appointment import Appointment
from app.models.organization_membership import OrganizationMembership
from app.models.patient_assignment import PatientAssignment
from app.models.user import Organization, Role, User
from app.security.auth import create_access_token


def headers_for(user):
    token = create_access_token(
        user_id=user.id,
        email=user.email,
        role=user.role,
        organization_id=user.organization_id,
    )

    headers = {
        "Authorization": f"Bearer {token}",
    }

    if user.organization_id:
        headers["X-Organization-ID"] = str(user.organization_id)

    return headers


async def create_assigned_appointment(db_session, patient, doctor):
    assignment = PatientAssignment(
        organization_id=doctor.organization_id,
        patient_id=patient.id,
        doctor_id=doctor.id,
        assigned_by_user_id=doctor.id,
        status="active",
    )

    db_session.add(assignment)

    appointment = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        organization_id=doctor.organization_id,
        appointment_date=date.today() + timedelta(days=7),
        appointment_time=time(10, 30),
        reason="Synthetic test consultation",
    )

    db_session.add(appointment)

    await db_session.flush()

    return assignment


async def create_user(db_session, role, organization_id=None):
    user = User(
        email=f"{role.value}_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used",
        full_name=f"Test {role.value}",
        role=role,
        organization_id=organization_id,
        is_active=True,
        is_verified=True,
    )

    db_session.add(user)
    await db_session.flush()

    if organization_id is not None:
        membership = OrganizationMembership(
            organization_id=organization_id,
            user_id=user.id,
            role=role.value,
            is_active=True,
        )

        db_session.add(membership)
        await db_session.flush()

    return user


@pytest.mark.asyncio
async def test_doctor_can_list_assigned_patients(
    client, db_session, doctor, patient
):
    await create_assigned_appointment(db_session, patient, doctor)

    response = await client.get(
        "/api/v1/patients",
        headers=headers_for(doctor),
    )

    assert response.status_code == 200
    assert any(item["id"] == str(patient.id) for item in response.json())


@pytest.mark.asyncio
async def test_doctor_cannot_list_unassigned_patients(
    client, db_session, doctor, patient
):
    response = await client.get(
        "/api/v1/patients",
        headers=headers_for(doctor),
    )

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_patient_cannot_list_patients(
    client, patient_headers
):
    response = await client.get(
        "/api/v1/patients",
        headers=patient_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_hospital_admin_cannot_list_patients(
    client, hospital_admin_headers
):
    response = await client.get(
        "/api/v1/patients",
        headers=hospital_admin_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_doctor_without_organization_cannot_list_patients(
    client, db_session
):
    doctor = await create_user(db_session, Role.DOCTOR)

    response = await client.get(
        "/api/v1/patients",
        headers=headers_for(doctor),
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_doctor_can_get_assigned_patient(
    client, db_session, doctor, patient
):
    await create_assigned_appointment(db_session, patient, doctor)

    response = await client.get(
        f"/api/v1/patients/{patient.id}",
        headers=headers_for(doctor),
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(patient.id)
    assert response.json()["email"] == patient.email
    assert len(response.json()["appointments"]) == 1


@pytest.mark.asyncio
async def test_doctor_cannot_get_unassigned_patient(
    client, doctor, patient
):
    response = await client.get(
        f"/api/v1/patients/{patient.id}",
        headers=headers_for(doctor),
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_doctor_cannot_get_patient_from_another_organization(
    client, db_session, doctor
):
    other_org = Organization(
        name="Another Hospital",
        slug=f"another-{uuid4().hex[:10]}",
    )
    db_session.add(other_org)
    await db_session.flush()

    other_patient = await create_user(
        db_session,
        Role.PATIENT,
        other_org.id,
    )

    response = await client.get(
        f"/api/v1/patients/{other_patient.id}",
        headers=headers_for(doctor),
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_doctor_cannot_get_nonexistent_patient(
    client, doctor
):
    response = await client.get(
        f"/api/v1/patients/{uuid4()}",
        headers=headers_for(doctor),
    )

    assert response.status_code == 404

