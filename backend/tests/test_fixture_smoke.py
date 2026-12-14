import pytest


@pytest.mark.asyncio
async def test_test_database_fixtures(
    client,
    db_session,
    patient,
    doctor,
    hospital_admin,
    system_admin,
    organization,
):
    assert patient.organization_id == organization.id
    assert doctor.organization_id == organization.id
    assert hospital_admin.organization_id == organization.id
    assert system_admin.organization_id is None

    assert client is not None
    assert db_session is not None