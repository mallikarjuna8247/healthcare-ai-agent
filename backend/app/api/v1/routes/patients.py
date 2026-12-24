
"""Patient information endpoints for doctors."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.appointment import Appointment
from app.models.organization_membership import OrganizationMembership
from app.models.patient_assignment import PatientAssignment
from app.models.user import User, Role
from app.schemas.patient import (
    PatientResponse,
    PatientDetailResponse,
    PatientAppointmentResponse,
    PatientCreateRequest,
)
from app.security.password import hash_password
from app.security.auth import get_current_active_user
from app.security.organization_context import (
    OrganizationContext,
    require_organization_roles,
)


router = APIRouter()


def assigned_patient_query(
    patient_id: UUID | None,
    doctor_id: UUID,
    organization_id: UUID,
):
    """Build a query for patients actively assigned to this doctor."""

    query = (
        select(User)
        .join(
            PatientAssignment,
            PatientAssignment.patient_id == User.id,
        )
        .join(
            OrganizationMembership,
            OrganizationMembership.user_id == User.id,
        )
        .where(
            PatientAssignment.organization_id == organization_id,
            PatientAssignment.doctor_id == doctor_id,
            PatientAssignment.status == "active",
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.role == "patient",
            OrganizationMembership.is_active.is_(True),
            User.role == Role.PATIENT,
            User.is_active.is_(True),
        )
    )

    if patient_id is not None:
        query = query.where(User.id == patient_id)

    return query


@router.post(
    "",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_patient(
    patient_data: PatientCreateRequest,
    current_user: Annotated[
        User,
        Depends(get_current_active_user),
    ],
    organization: Annotated[
        OrganizationContext,
        Depends(require_organization_roles("doctor")),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a patient account and hospital membership."""

    organization_id = organization.organization_id

    email = str(patient_data.email).strip().lower()

    existing_result = await db.execute(
        select(User).where(User.email == email)
    )

    if existing_result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email address already exists.",
        )

    patient = User(
        email=email,
        hashed_password=hash_password(patient_data.password),
        full_name=patient_data.full_name.strip(),
        role=Role.PATIENT,
        # Retained for compatibility with legacy code.
        # Hospital authorization must use OrganizationMembership.
        organization_id=organization_id,
        is_active=True,
        is_verified=True,
    )

    try:
        db.add(patient)
        await db.flush()

        membership = OrganizationMembership(
            organization_id=organization_id,
            user_id=patient.id,
            role="patient",
            is_active=True,
        )

        db.add(membership)

        await db.commit()
        await db.refresh(patient)

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Patient account or hospital membership conflicts with an existing record.",
        )

    return patient


@router.get(
    "",
    response_model=list[PatientResponse],
)
async def list_patients(
    current_user: Annotated[
        User,
        Depends(get_current_active_user),
    ],
    organization: Annotated[
        OrganizationContext,
        Depends(require_organization_roles("doctor")),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List patients actively assigned to this doctor."""

    query = assigned_patient_query(
        patient_id=None,
        doctor_id=current_user.id,
        organization_id=organization.organization_id,
    ).order_by(User.created_at.desc())

    result = await db.execute(query)

    return result.scalars().all()


@router.get(
    "/{patient_id}",
    response_model=PatientDetailResponse,
)
async def get_patient(
    patient_id: UUID,
    current_user: Annotated[
        User,
        Depends(get_current_active_user),
    ],
    organization: Annotated[
        OrganizationContext,
        Depends(require_organization_roles("doctor")),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Retrieve an actively assigned patient and appointment history."""

    patient_query = assigned_patient_query(
        patient_id=patient_id,
        doctor_id=current_user.id,
        organization_id=organization.organization_id,
    )

    patient_result = await db.execute(patient_query)
    patient = patient_result.scalar_one_or_none()

    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found",
        )

    appointment_query = (
        select(Appointment)
        .where(
            Appointment.patient_id == patient_id,
            Appointment.doctor_id == current_user.id,
            Appointment.organization_id == organization.organization_id,
        )
        .order_by(
            Appointment.appointment_date.desc(),
            Appointment.appointment_time.desc(),
        )
    )

    appointment_result = await db.execute(appointment_query)
    appointments = appointment_result.scalars().all()

    return PatientDetailResponse(
        id=patient.id,
        full_name=patient.full_name,
        email=patient.email,
        is_active=patient.is_active,
        created_at=patient.created_at,
        appointments=[
            PatientAppointmentResponse.model_validate(appointment)
            for appointment in appointments
        ],
    )
