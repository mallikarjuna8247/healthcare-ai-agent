"""Appointment management endpoints with role-based access control."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.appointment import Appointment, AppointmentStatus
from app.models.user import User, Role
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentUpdate,
    AppointmentStatusUpdate,
    AppointmentAssign,
    AppointmentResponse,
)
from app.security.auth import get_current_active_user

router = APIRouter()


def get_appointment_scope(query, current_user: User):
    """Restrict appointment queries according to the user's role."""

    if current_user.role == Role.PATIENT:
        return query.where(Appointment.patient_id == current_user.id)

    if current_user.role == Role.DOCTOR:
        return query.where(Appointment.doctor_id == current_user.id)

    if current_user.role == Role.HOSPITAL_ADMIN:
        if current_user.organization_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Hospital admin is not associated with an organization",
            )

        return query.where(
            Appointment.organization_id == current_user.organization_id
        )

    if current_user.role == Role.SYSTEM_ADMIN:
        return query

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not authorized to access appointments",
    )


async def get_accessible_appointment(
    appointment_id: UUID,
    current_user: User,
    db: AsyncSession,
) -> Appointment:
    """Retrieve an appointment within the current user's access scope."""

    query = select(Appointment).where(
        Appointment.id == appointment_id
    )

    query = get_appointment_scope(query, current_user)

    result = await db.execute(query)
    appointment = result.scalar_one_or_none()

    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found",
        )

    return appointment



@router.post(
    "",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_appointment(
    appointment_data: AppointmentCreate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create an appointment request for the authenticated patient."""

    if current_user.role != Role.PATIENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can request appointments",
        )

    doctor_id = None

    if appointment_data.doctor_id is not None:
        if current_user.organization_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patient is not associated with an organization",
            )

        doctor_result = await db.execute(
            select(User).where(User.id == appointment_data.doctor_id)
        )
        doctor = doctor_result.scalar_one_or_none()

        if (
            doctor is None
            or doctor.role != Role.DOCTOR
            or not doctor.is_active
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Active doctor not found",
            )

        if doctor.organization_id != current_user.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Doctor must belong to the patient's organization",
            )

        doctor_id = doctor.id

    appointment = Appointment(
        patient_id=current_user.id,
        organization_id=current_user.organization_id,
        doctor_id=doctor_id,
        appointment_date=appointment_data.appointment_date,
        appointment_time=appointment_data.appointment_time,
        reason=appointment_data.reason,
        notes=appointment_data.notes,
        status=AppointmentStatus.PENDING,
    )

    db.add(appointment)
    await db.commit()
    await db.refresh(appointment)

    return AppointmentResponse.model_validate(appointment)

@router.get(
    "",
    response_model=list[AppointmentResponse],
)
async def list_appointments(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    status_filter: AppointmentStatus | None = Query(
        None,
        alias="status",
    ),
):
    """List appointments visible to the authenticated user."""

    query = select(Appointment)
    query = get_appointment_scope(query, current_user)

    if status_filter is not None:
        query = query.where(Appointment.status == status_filter)

    query = (
        query
        .order_by(
            Appointment.appointment_date.desc(),
            Appointment.appointment_time.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    result = await db.execute(query)
    appointments = result.scalars().all()

    return [
        AppointmentResponse.model_validate(appointment)
        for appointment in appointments
    ]


@router.get(
    "/{appointment_id}",
    response_model=AppointmentResponse,
)
async def get_appointment(
    appointment_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Retrieve one appointment within the user's access scope."""

    appointment = await get_accessible_appointment(
        appointment_id,
        current_user,
        db,
    )

    return AppointmentResponse.model_validate(appointment)


@router.patch(
    "/{appointment_id}",
    response_model=AppointmentResponse,
)
async def update_appointment(
    appointment_id: UUID,
    appointment_data: AppointmentUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Allow a patient to update their pending appointment request."""

    if current_user.role != Role.PATIENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can edit their appointment requests",
        )

    appointment = await get_accessible_appointment(
        appointment_id,
        current_user,
        db,
    )

    if appointment.status != AppointmentStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending appointments can be edited",
        )

    update_data = appointment_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(appointment, field, value)

    await db.commit()
    await db.refresh(appointment)

    return AppointmentResponse.model_validate(appointment)


@router.patch(
    "/{appointment_id}/status",
    response_model=AppointmentResponse,
)
async def update_appointment_status(
    appointment_id: UUID,
    status_data: AppointmentStatusUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Change appointment status according to role and transition rules."""

    appointment = await get_accessible_appointment(
        appointment_id,
        current_user,
        db,
    )

    new_status = status_data.status
    old_status = appointment.status

    # Patients may only cancel their own pending or confirmed appointments.
    if current_user.role == Role.PATIENT:
        if new_status != AppointmentStatus.CANCELLED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients can only cancel their appointments",
            )

        if old_status not in (
            AppointmentStatus.PENDING,
            AppointmentStatus.CONFIRMED,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This appointment cannot be cancelled",
            )

    elif current_user.role == Role.DOCTOR:
        allowed_transitions = {
            AppointmentStatus.PENDING: {
                AppointmentStatus.CONFIRMED,
                AppointmentStatus.CANCELLED,
            },
            AppointmentStatus.CONFIRMED: {
                AppointmentStatus.COMPLETED,
                AppointmentStatus.CANCELLED,
            },
        }

        if new_status not in allowed_transitions.get(old_status, set()):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Invalid appointment status transition",
            )

    elif current_user.role == Role.HOSPITAL_ADMIN:
        allowed_transitions = {
            AppointmentStatus.PENDING: {
                AppointmentStatus.CONFIRMED,
                AppointmentStatus.CANCELLED,
            },
            AppointmentStatus.CONFIRMED: {
                AppointmentStatus.COMPLETED,
                AppointmentStatus.CANCELLED,
            },
        }

        if new_status not in allowed_transitions.get(old_status, set()):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Invalid appointment status transition",
            )

    elif current_user.role == Role.SYSTEM_ADMIN:
        allowed_transitions = {
            AppointmentStatus.PENDING: {
                AppointmentStatus.CONFIRMED,
                AppointmentStatus.CANCELLED,
            },
            AppointmentStatus.CONFIRMED: {
                AppointmentStatus.COMPLETED,
                AppointmentStatus.CANCELLED,
            },
        }

        if new_status not in allowed_transitions.get(old_status, set()):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Invalid appointment status transition",
            )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to update appointment status",
        )

    # An appointment must have an assigned doctor before confirmation.
    if (
        new_status == AppointmentStatus.CONFIRMED
        and appointment.doctor_id is None
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Assign a doctor before confirming the appointment",
        )

    appointment.status = new_status

    await db.commit()
    await db.refresh(appointment)

    return AppointmentResponse.model_validate(appointment)


@router.patch(
    "/{appointment_id}/assign",
    response_model=AppointmentResponse,
)
async def assign_appointment(
    appointment_id: UUID,
    assignment_data: AppointmentAssign,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Assign an appointment to a doctor."""

    if current_user.role not in (
        Role.HOSPITAL_ADMIN,
        Role.SYSTEM_ADMIN,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only hospital admins and system admins can assign doctors",
        )

    appointment = await get_accessible_appointment(
        appointment_id,
        current_user,
        db,
    )

    if appointment.status != AppointmentStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending appointments can be assigned",
        )

    doctor_result = await db.execute(
        select(User).where(User.id == assignment_data.doctor_id)
    )
    doctor = doctor_result.scalar_one_or_none()

    if doctor is None or doctor.role != Role.DOCTOR or not doctor.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active doctor not found",
        )

    if appointment.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Appointment is not associated with an organization",
        )

    if doctor.organization_id != appointment.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor must belong to the appointment organization",
        )

    appointment.doctor_id = doctor.id

    await db.commit()
    await db.refresh(appointment)

    return AppointmentResponse.model_validate(appointment)
