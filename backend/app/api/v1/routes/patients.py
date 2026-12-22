"""Patient information endpoints for doctors."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.appointment import Appointment
from app.models.user import User, Role
from app.schemas.patient import (
    PatientResponse,
    PatientDetailResponse,
    PatientAppointmentResponse,
    PatientCreateRequest
)
from app.security.password import hash_password
from app.security.auth import get_current_active_user


router = APIRouter()

@router.post(
    "",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_patient(
    patient_data: PatientCreateRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a patient in the authenticated doctor's organization."""
    ensure_doctor(current_user)

    email = str(patient_data.email).strip().lower()
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email address already exists.",
        )

    patient = User(
        email=email,
        hashed_password=hash_password(patient_data.password),
        full_name=patient_data.full_name.strip(),
        role=Role.PATIENT,
        organization_id=current_user.organization_id,
        is_active=True,
        is_verified=True,
    )
    db.add(patient)
    await db.commit()
    await db.refresh(patient)
    return patient



def ensure_doctor(current_user: User) -> None:
    """Restrict patient information access to doctors."""

    if current_user.role != Role.DOCTOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only doctors can access patient information",
        )

    if current_user.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor is not associated with an organization",
        )


@router.get(
    "",
    response_model=list[PatientResponse],
)
async def list_patients(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List patients who have appointments assigned to this doctor."""

    ensure_doctor(current_user)

    query = (
        select(User)
        .join(Appointment, Appointment.patient_id == User.id)
        .where(
            Appointment.doctor_id == current_user.id,
            Appointment.organization_id == current_user.organization_id,
            User.organization_id == current_user.organization_id,
            User.role == Role.PATIENT,
        )
        .distinct()
        .order_by(User.created_at.desc())
    )

    result = await db.execute(query)

    return result.scalars().all()


@router.get(
    "/{patient_id}",
    response_model=PatientDetailResponse,
)
async def get_patient(
    patient_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Retrieve a patient and their appointment history for this doctor."""

    ensure_doctor(current_user)

    patient_query = (
        select(User)
        .join(Appointment, Appointment.patient_id == User.id)
        .where(
            User.id == patient_id,
            User.role == Role.PATIENT,
            User.organization_id == current_user.organization_id,
            Appointment.doctor_id == current_user.id,
            Appointment.organization_id == current_user.organization_id,
        )
    )

    patient_result = await db.execute(patient_query)
    patient = patient_result.scalars().first()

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
            Appointment.organization_id == current_user.organization_id,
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