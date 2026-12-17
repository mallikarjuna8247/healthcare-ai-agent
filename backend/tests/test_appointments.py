from datetime import date, timedelta
from uuid import uuid4

import pytest

from app.models.appointment import AppointmentStatus
from app.models.user import Organization, Role, User
from app.security.auth import create_access_token


def appointment_payload():
    return {
        "appointment_date": (date.today() + timedelta(days=7)).isoformat(),
        "appointment_time": "10:30:00",
        "reason": "Routine medical consultation",
        "notes": "Synthetic test appointment",
    }


async def create_appointment(client, headers):
    response = await client.post(
        "/api/v1/appointments",
        json=appointment_payload(),
        headers=headers,
    )

    assert response.status_code == 201
    return response.json()


def headers_for(user):
    token = create_access_token(
        user_id=user.id,
        email=user.email,
        role=user.role,
        organization_id=user.organization_id,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_patient_cannot_view_another_patients_appointment(
    client, patient_headers, patient, db_session, organization
):
    other_patient = User(
        email=f"other_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used",
        role=Role.PATIENT,
        organization_id=organization.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(other_patient)
    await db_session.flush()

    appointment = await create_appointment(client, patient_headers)

    response = await client.get(
        f"/api/v1/appointments/{appointment['id']}",
        headers=headers_for(other_patient),
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_unassigned_doctor_cannot_view_appointment(
    client, patient_headers, doctor_headers
):
    appointment = await create_appointment(client, patient_headers)

    response = await client.get(
        f"/api/v1/appointments/{appointment['id']}",
        headers=doctor_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_hospital_admin_cannot_access_another_organization(
    client, patient_headers, db_session
):
    other_org = Organization(
        name="Other Test Hospital",
        slug=f"other-hospital-{uuid4().hex[:10]}",
    )
    db_session.add(other_org)
    await db_session.flush()

    other_admin = User(
        email=f"admin_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used",
        role=Role.HOSPITAL_ADMIN,
        organization_id=other_org.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(other_admin)
    await db_session.flush()

    appointment = await create_appointment(client, patient_headers)

    response = await client.get(
        f"/api/v1/appointments/{appointment['id']}",
        headers=headers_for(other_admin),
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_hospital_admin_cannot_assign_doctor_from_another_org(
    client, patient_headers, hospital_admin_headers, db_session
):
    other_org = Organization(
        name="Different Hospital",
        slug=f"different-hospital-{uuid4().hex[:10]}",
    )
    db_session.add(other_org)
    await db_session.flush()

    other_doctor = User(
        email=f"doctor_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used",
        role=Role.DOCTOR,
        organization_id=other_org.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(other_doctor)
    await db_session.flush()

    appointment = await create_appointment(client, patient_headers)

    response = await client.patch(
        f"/api/v1/appointments/{appointment['id']}/assign",
        json={"doctor_id": str(other_doctor.id)},
        headers=hospital_admin_headers,
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Doctor must belong to the appointment organization"
    )


@pytest.mark.asyncio
async def test_patient_cannot_confirm_appointment(
    client, patient_headers, patient
):
    appointment = await create_appointment(client, patient_headers)

    response = await client.patch(
        f"/api/v1/appointments/{appointment['id']}/status",
        json={"status": AppointmentStatus.CONFIRMED.value},
        headers=patient_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_patient_cannot_edit_confirmed_appointment(
    client, patient_headers, hospital_admin_headers, doctor, doctor_headers
):
    appointment = await create_appointment(client, patient_headers)

    assignment = await client.patch(
        f"/api/v1/appointments/{appointment['id']}/assign",
        json={"doctor_id": str(doctor.id)},
        headers=hospital_admin_headers,
    )
    assert assignment.status_code == 200

    confirmation = await client.patch(
        f"/api/v1/appointments/{appointment['id']}/status",
        json={"status": AppointmentStatus.CONFIRMED.value},
        headers=doctor_headers,
    )
    assert confirmation.status_code == 200

    response = await client.patch(
        f"/api/v1/appointments/{appointment['id']}",
        json={"reason": "Attempted unauthorized update"},
        headers=patient_headers,
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_patient_creates_appointment(client, patient_headers):
    response = await client.post(
        "/api/v1/appointments",
        json=appointment_payload(),
        headers=patient_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["reason"] == "Routine medical consultation"
    assert data["status"] == AppointmentStatus.PENDING.value


@pytest.mark.asyncio
async def test_non_patient_cannot_create_appointment(
    client, doctor_headers
):
    response = await client.post(
        "/api/v1/appointments",
        json=appointment_payload(),
        headers=doctor_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_patient_can_list_own_appointments(
    client, patient_headers
):
    await create_appointment(client, patient_headers)

    response = await client.get(
        "/api/v1/appointments",
        headers=patient_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert data[0]["reason"] == "Routine medical consultation"


@pytest.mark.asyncio
async def test_patient_can_update_pending_appointment(
    client, patient_headers
):
    appointment = await create_appointment(client, patient_headers)

    response = await client.patch(
        f"/api/v1/appointments/{appointment['id']}",
        json={"reason": "Updated consultation reason"},
        headers=patient_headers,
    )

    assert response.status_code == 200
    assert response.json()["reason"] == "Updated consultation reason"


@pytest.mark.asyncio
async def test_patient_can_cancel_pending_appointment(
    client, patient_headers
):
    appointment = await create_appointment(client, patient_headers)

    response = await client.patch(
        f"/api/v1/appointments/{appointment['id']}/status",
        json={"status": AppointmentStatus.CANCELLED.value},
        headers=patient_headers,
    )

    assert response.status_code == 200
    assert response.json()["status"] == AppointmentStatus.CANCELLED.value


@pytest.mark.asyncio
async def test_appointment_cannot_be_confirmed_without_doctor(
    client, patient_headers, hospital_admin_headers
):
    appointment = await create_appointment(client, patient_headers)

    response = await client.patch(
        f"/api/v1/appointments/{appointment['id']}/status",
        json={"status": AppointmentStatus.CONFIRMED.value},
        headers=hospital_admin_headers,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Assign a doctor before confirming the appointment"
    )


@pytest.mark.asyncio
async def test_hospital_admin_can_assign_doctor(
    client, patient_headers, hospital_admin_headers, doctor
):
    appointment = await create_appointment(client, patient_headers)

    response = await client.patch(
        f"/api/v1/appointments/{appointment['id']}/assign",
        json={"doctor_id": str(doctor.id)},
        headers=hospital_admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["doctor_id"] == str(doctor.id)


@pytest.mark.asyncio
async def test_assigned_doctor_can_confirm_appointment(
    client, patient_headers, hospital_admin_headers,
    doctor, doctor_headers
):
    appointment = await create_appointment(client, patient_headers)

    assignment = await client.patch(
        f"/api/v1/appointments/{appointment['id']}/assign",
        json={"doctor_id": str(doctor.id)},
        headers=hospital_admin_headers,
    )
    assert assignment.status_code == 200

    response = await client.patch(
        f"/api/v1/appointments/{appointment['id']}/status",
        json={"status": AppointmentStatus.CONFIRMED.value},
        headers=doctor_headers,
    )

    assert response.status_code == 200
    assert response.json()["status"] == AppointmentStatus.CONFIRMED.value



@pytest.mark.asyncio
async def test_patient_can_create_appointment_with_doctor(
    client, patient_headers, doctor
):
    payload = appointment_payload()
    payload["doctor_id"] = str(doctor.id)

    response = await client.post(
        "/api/v1/appointments",
        json=payload,
        headers=patient_headers,
    )

    assert response.status_code == 201
    assert response.json()["doctor_id"] == str(doctor.id)


@pytest.mark.asyncio
async def test_patient_cannot_select_doctor_from_another_org(
    client, patient_headers, db_session
):
    other_org = Organization(
        name="Other Hospital",
        slug=f"other-{uuid4().hex[:10]}",
    )
    db_session.add(other_org)
    await db_session.flush()

    other_doctor = User(
        email=f"other_doctor_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used",
        role=Role.DOCTOR,
        organization_id=other_org.id,
        is_active=True,
        is_verified=True,
    )
    db_session.add(other_doctor)
    await db_session.flush()

    payload = appointment_payload()
    payload["doctor_id"] = str(other_doctor.id)

    response = await client.post(
        "/api/v1/appointments",
        json=payload,
        headers=patient_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_patient_can_list_organization_doctors(
    client, patient_headers, doctor
):
    response = await client.get(
        "/api/v1/doctors",
        headers=patient_headers,
    )

    assert response.status_code == 200

    doctors = response.json()
    assert any(item["id"] == str(doctor.id) for item in doctors)

