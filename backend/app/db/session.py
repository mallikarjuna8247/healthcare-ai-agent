"""Database session management."""

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from sqlalchemy import text

from app.core.config import settings
from app.db.base import Base

from app.models import (
    User,
    Organization,
    Conversation,
    Message,
    Document,
    DocumentChunk,
    AuditLog,
    Medication,
    Appointment,
    ClinicalNote,
    OrganizationMembership,
    Department,
    DoctorDepartment,
    PatientAssignment,
)

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


async def check_database_connection() -> bool:

    async with engine.connect() as connection:

        await connection.execute(
            text("SELECT 1")
        )

    return True


async def close_database_connection():

    await engine.dispose()