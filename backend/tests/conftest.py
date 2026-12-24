"""Shared fixtures for isolated API tests."""

import os

# Force all test imports to use the isolated test database.
os.environ["DATABASE_URL"] = (
    "postgresql+asyncpg://healthcare_user:"
    "healthcare_dev_password@db:5432/healthcare_test_db"
)

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from app.models.organization_membership import OrganizationMembership
from app.main import app
from app.db.session import get_db
from app.models import Organization, Role, User
from app.security.auth import create_access_token


TEST_DATABASE_URL = os.environ["DATABASE_URL"]

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    pool_pre_ping=True,
)

TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest_asyncio.fixture
async def db_session():
    """Provide a transaction that is rolled back after each test."""

    async with test_engine.connect() as connection:
        transaction = await connection.begin()

        session = AsyncSession(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )

        async def override_get_db():
            yield session

        app.dependency_overrides[get_db] = override_get_db

        try:
            yield session
        finally:
            app.dependency_overrides.pop(get_db, None)
            await session.close()
            await transaction.rollback()


@pytest_asyncio.fixture
async def client(db_session):
    """Provide an HTTP client using the isolated test database."""

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as test_client:
        yield test_client


@pytest_asyncio.fixture
async def organization(db_session):
    """Create a test organization."""

    from uuid import uuid4

    org = Organization(
        name="Test Hospital",
        slug=f"test-hospital-{uuid4().hex[:10]}",
        description="Synthetic organization for automated tests",
    )

    db_session.add(org)
    await db_session.flush()

    return org


async def create_test_user(db_session, role, organization_id=None):
    """Create a synthetic user for API tests."""

    from uuid import uuid4

    user = User(
        email=f"{role.value}_{uuid4().hex[:10]}@example.test",
        hashed_password="not-used-in-token-auth-tests",
        full_name=f"Test {role.value.replace('_', ' ').title()}",
        role=role,
        organization_id=organization_id,
        is_active=True,
        is_verified=True,
    )

    db_session.add(user)
    await db_session.flush()

    return user

async def create_organization_membership(
    db_session,
    user,
    organization_id,
):
    membership = OrganizationMembership(
        organization_id=organization_id,
        user_id=user.id,
        role=user.role.value,
        is_active=True,
    )

    db_session.add(membership)
    await db_session.flush()

    return membership


@pytest_asyncio.fixture
async def patient(db_session, organization):
    user = await create_test_user(
        db_session,
        Role.PATIENT,
        organization.id,
    )

    await create_organization_membership(
        db_session, user, organization.id
    )

    return user


@pytest_asyncio.fixture
async def doctor(db_session, organization):
    user = await create_test_user(
        db_session,
        Role.DOCTOR,
        organization.id,
    )

    await create_organization_membership(
        db_session, user, organization.id
    )

    return user


@pytest_asyncio.fixture
async def hospital_admin(db_session, organization):
    user = await create_test_user(
        db_session,
        Role.HOSPITAL_ADMIN,
        organization.id,
    )

    await create_organization_membership(
        db_session, user, organization.id
    )

    return user


@pytest_asyncio.fixture
async def system_admin(db_session):
    return await create_test_user(
        db_session,
        Role.SYSTEM_ADMIN,
    )


def make_auth_headers(user):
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


@pytest_asyncio.fixture
async def patient_headers(patient):
    return make_auth_headers(patient)


@pytest_asyncio.fixture
async def doctor_headers(doctor):
    return make_auth_headers(doctor)


@pytest_asyncio.fixture
async def hospital_admin_headers(hospital_admin):
    return make_auth_headers(hospital_admin)


@pytest_asyncio.fixture
async def system_admin_headers(system_admin):
    return make_auth_headers(system_admin)
