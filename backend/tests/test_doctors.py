
"""Doctor listing endpoint tests."""

from uuid import uuid4

import pytest

from app.models.user import Organization, Role, User


async def create_doctor(db_session, organization_id, active=True):
    doctor = User(
        email=f"doctor_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used",
        full_name="Test Doctor",
        role=Role.DOCTOR,
        organization_id=organization_id,
        is_active=active,
        is_verified=True,
    )
    db_session.add(doctor)
    await db_session.flush()
    return doctor


@pytest.mark.asyncio
async def test_patient_can_list_organization_doctors(
    client, patient_headers, doctor
):
    response = await client.get(
        "/api/v1/doctors",
        headers=patient_headers,
    )

    assert response.status_code == 200
    assert any(
        item["id"] == str(doctor.id)
        for item in response.json()
    )


@pytest.mark.asyncio
async def test_inactive_doctors_are_excluded(
    client, db_session, organization, patient_headers
):
    inactive_doctor = await create_doctor(
        db_session,
        organization.id,
        active=False,
    )

    response = await client.get(
        "/api/v1/doctors",
        headers=patient_headers,
    )

    assert response.status_code == 200
    assert all(
        item["id"] != str(inactive_doctor.id)
        for item in response.json()
    )


@pytest.mark.asyncio
async def test_doctors_from_other_organizations_are_excluded(
    client, db_session, patient_headers
):
    other_org = Organization(
        name="Different Hospital",
        slug=f"different-{uuid4().hex[:10]}",
    )
    db_session.add(other_org)
    await db_session.flush()

    other_doctor = await create_doctor(
        db_session,
        other_org.id,
    )

    response = await client.get(
        "/api/v1/doctors",
        headers=patient_headers,
    )

    assert response.status_code == 200
    assert all(
        item["id"] != str(other_doctor.id)
        for item in response.json()
    )


@pytest.mark.asyncio
async def test_doctor_cannot_list_doctors(
    client, doctor_headers
):
    response = await client.get(
        "/api/v1/doctors",
        headers=doctor_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_hospital_admin_cannot_list_doctors(
    client, hospital_admin_headers
):
    response = await client.get(
        "/api/v1/doctors",
        headers=hospital_admin_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_system_admin_cannot_list_doctors(
    client, system_admin_headers
):
    response = await client.get(
        "/api/v1/doctors",
        headers=system_admin_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_patient_without_organization_gets_empty_list(
    client, db_session
):
    patient = User(
        email=f"patient_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used",
        full_name="Patient Without Organization",
        role=Role.PATIENT,
        organization_id=None,
        is_active=True,
        is_verified=True,
    )
    db_session.add(patient)
    await db_session.flush()

    from app.security.auth import create_access_token

    token = create_access_token(
        user_id=patient.id,
        email=patient.email,
        role=patient.role,
        organization_id=None,
    )

    response = await client.get(
        "/api/v1/doctors",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json() == []
