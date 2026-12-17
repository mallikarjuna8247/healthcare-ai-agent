
"""Clinical note management endpoints for doctors."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.appointment import Appointment
from app.models.clinical_note import ClinicalNote
from app.models.user import User, Role
from app.schemas.clinical_note import (
    ClinicalNoteCreate,
    ClinicalNoteResponse,
)
from app.security.auth import get_current_active_user
from app.security.permissions import Permission, RolePermissions

router = APIRouter()


def ensure_doctor_permission(
    current_user: User,
    permission: Permission,
) -> None:
    """Validate doctor role, organization and requested permission."""

    if current_user.role != Role.DOCTOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only doctors can access clinical notes",
        )

    if current_user.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor is not associated with an organization",
        )

    if not RolePermissions.has_permission(
        current_user.role,
        permission,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permission for this operation",
        )


async def verify_patient_access(
    patient_id: UUID,
    current_user: User,
    db: AsyncSession,
) -> User:
    """Verify that the patient is assigned to this doctor."""

    patient_query = (
        select(User)
        .join(
            Appointment,
            Appointment.patient_id == User.id,
        )
        .where(
            User.id == patient_id,
            User.role == Role.PATIENT,
            User.organization_id == current_user.organization_id,
            Appointment.doctor_id == current_user.id,
            Appointment.organization_id == current_user.organization_id,
        )
    )

    result = await db.execute(patient_query)
    patient = result.scalars().first()

    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found",
        )

    return patient


def build_clinical_note_response(
    note: ClinicalNote,
) -> ClinicalNoteResponse:
    """Build a response containing patient and doctor names."""

    return ClinicalNoteResponse(
        id=note.id,
        patient_id=note.patient_id,
        doctor_id=note.doctor_id,
        organization_id=note.organization_id,
        patient_name=note.patient.full_name,
        doctor_name=note.doctor.full_name,
        note_type=note.note_type,
        content=note.content,
        created_at=note.created_at,
    )


@router.post(
    "",
    response_model=ClinicalNoteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_clinical_note(
    note_data: ClinicalNoteCreate,
    current_user: Annotated[
        User,
        Depends(get_current_active_user),
    ],
    db: Annotated[
        AsyncSession,
        Depends(get_db),
    ],
):
    """Create a clinical note for an assigned patient."""

    ensure_doctor_permission(
        current_user,
        Permission.CLINICAL_NOTES_WRITE,
    )

    await verify_patient_access(
        note_data.patient_id,
        current_user,
        db,
    )

    note = ClinicalNote(
        patient_id=note_data.patient_id,
        doctor_id=current_user.id,
        organization_id=current_user.organization_id,
        note_type=note_data.note_type,
        content=note_data.content,
    )

    db.add(note)
    await db.commit()

    result = await db.execute(
        select(ClinicalNote)
        .where(ClinicalNote.id == note.id)
    )

    note = result.scalar_one()

    return build_clinical_note_response(note)


@router.get(
    "",
    response_model=list[ClinicalNoteResponse],
)
async def list_clinical_notes(
    current_user: Annotated[
        User,
        Depends(get_current_active_user),
    ],
    db: Annotated[
        AsyncSession,
        Depends(get_db),
    ],
    patient_id: UUID | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    """List clinical notes authored by the authenticated doctor."""

    ensure_doctor_permission(
        current_user,
        Permission.CLINICAL_NOTES_READ,
    )

    query = (
        select(ClinicalNote)
        .where(
            ClinicalNote.doctor_id == current_user.id,
            ClinicalNote.organization_id == current_user.organization_id,
        )
    )

    if patient_id is not None:
        await verify_patient_access(
            patient_id,
            current_user,
            db,
        )

        query = query.where(
            ClinicalNote.patient_id == patient_id,
        )

    query = (
        query
        .order_by(ClinicalNote.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    result = await db.execute(query)
    notes = result.scalars().all()

    return [
        build_clinical_note_response(note)
        for note in notes
    ]
