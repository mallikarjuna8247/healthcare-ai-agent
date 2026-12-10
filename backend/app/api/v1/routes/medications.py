
"""Medication management endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.medication import Medication
from app.models.user import User, Role
from app.schemas.medication import (
    MedicationCreate,
    MedicationUpdate,
    MedicationResponse,
)
from app.security.auth import get_current_active_user

router = APIRouter()


def ensure_patient(current_user: User) -> None:
    """Restrict medication management to patient accounts."""
    if current_user.role != Role.PATIENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can manage their medications",
        )


async def get_patient_medication(
    medication_id: UUID,
    current_user: User,
    db: AsyncSession,
) -> Medication:
    """Retrieve a medication belonging to the authenticated patient."""

    result = await db.execute(
        select(Medication).where(
            Medication.id == medication_id,
            Medication.patient_id == current_user.id,
        )
    )

    medication = result.scalar_one_or_none()

    if medication is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medication not found",
        )

    return medication


@router.post(
    "",
    response_model=MedicationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_medication(
    medication_data: MedicationCreate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a medication for the authenticated patient."""

    ensure_patient(current_user)

    medication = Medication(
        patient_id=current_user.id,
        organization_id=current_user.organization_id,
        prescribed_by_user_id=None,
        name=medication_data.name,
        dosage=medication_data.dosage,
        route=medication_data.route,
        frequency=medication_data.frequency,
        instructions=medication_data.instructions,
        start_date=medication_data.start_date,
        end_date=medication_data.end_date,
        status=medication_data.status,
    )

    db.add(medication)
    await db.commit()
    await db.refresh(medication)

    return MedicationResponse.model_validate(medication)


@router.get(
    "",
    response_model=list[MedicationResponse],
)
async def list_medications(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
):
    """List medications belonging to the authenticated patient."""

    ensure_patient(current_user)

    query = select(Medication).where(
        Medication.patient_id == current_user.id
    )

    if status_filter:
        from app.models.medication import MedicationStatus

        try:
            medication_status = MedicationStatus(status_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid medication status",
            )

        query = query.where(Medication.status == medication_status)

    query = (
        query
        .order_by(Medication.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    result = await db.execute(query)
    medications = result.scalars().all()

    return [
        MedicationResponse.model_validate(medication)
        for medication in medications
    ]


@router.get(
    "/{medication_id}",
    response_model=MedicationResponse,
)
async def get_medication(
    medication_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Retrieve one medication belonging to the authenticated patient."""

    ensure_patient(current_user)

    medication = await get_patient_medication(
        medication_id,
        current_user,
        db,
    )

    return MedicationResponse.model_validate(medication)


@router.patch(
    "/{medication_id}",
    response_model=MedicationResponse,
)
async def update_medication(
    medication_id: UUID,
    medication_data: MedicationUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a medication belonging to the authenticated patient."""

    ensure_patient(current_user)

    medication = await get_patient_medication(
        medication_id,
        current_user,
        db,
    )

    update_data = medication_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(medication, field, value)

    # Validate the final date combination, including partial updates.
    if medication.end_date and medication.end_date < medication.start_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="End date cannot be before start date",
        )

    await db.commit()
    await db.refresh(medication)

    return MedicationResponse.model_validate(medication)


@router.delete(
    "/{medication_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_medication(
    medication_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Delete a medication belonging to the authenticated patient."""

    ensure_patient(current_user)

    medication = await get_patient_medication(
        medication_id,
        current_user,
        db,
    )

    await db.delete(medication)
    await db.commit()
