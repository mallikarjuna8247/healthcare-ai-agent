
"""Patient-doctor assignment endpoints."""

from typing import Annotated
from uuid import UUID
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.department import Department
from app.models.doctor_department import DoctorDepartment
from app.models.organization_membership import OrganizationMembership
from app.models.patient_assignment import PatientAssignment
from app.models.user import User
from app.schemas.patient_assignment import (
    PatientAssignmentCreateRequest,
    PatientAssignmentDetailResponse,
    PatientAssignmentResponse,
)
from app.security.auth import get_current_active_user
from app.security.organization_context import (
    OrganizationContext,
    require_organization_roles,
)

router = APIRouter()


@router.post(
    "",
    response_model=PatientAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_patient_assignment(
    payload: PatientAssignmentCreateRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    organization: Annotated[
        OrganizationContext,
        Depends(require_organization_roles("hospital_admin")),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Assign a hospital patient to a hospital doctor."""

    organization_id = organization.organization_id

    # 1. Validate patient membership in this hospital.
    patient_membership_result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == payload.patient_id,
            OrganizationMembership.is_active.is_(True),
        )
    )
    patient_membership = patient_membership_result.scalar_one_or_none()

    if patient_membership is None or patient_membership.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active patient membership was not found in this hospital.",
        )

    # 2. Validate doctor membership in this hospital.
    doctor_membership_result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == payload.doctor_id,
            OrganizationMembership.is_active.is_(True),
        )
    )
    doctor_membership = doctor_membership_result.scalar_one_or_none()

    if doctor_membership is None or doctor_membership.role != "doctor":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active doctor membership was not found in this hospital.",
        )

    # 3. Ensure both user accounts are active.
    users_result = await db.execute(
        select(User).where(
            User.id.in_([payload.patient_id, payload.doctor_id]),
            User.is_active.is_(True),
        )
    )
    active_user_ids = {user.id for user in users_result.scalars().all()}

    if payload.patient_id not in active_user_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient account is inactive.",
        )

    if payload.doctor_id not in active_user_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Doctor account is inactive.",
        )

    # 4. Validate optional department and doctor's department assignment.
    if payload.department_id is not None:
        department_result = await db.execute(
            select(Department).where(
                Department.id == payload.department_id,
                Department.organization_id == organization_id,
                Department.is_active.is_(True),
            )
        )
        department = department_result.scalar_one_or_none()

        if department is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Active department was not found in this hospital.",
            )

        doctor_department_result = await db.execute(
            select(DoctorDepartment).where(
                DoctorDepartment.organization_id == organization_id,
                DoctorDepartment.department_id == payload.department_id,
                DoctorDepartment.doctor_id == payload.doctor_id,
                DoctorDepartment.is_active.is_(True),
            )
        )

        doctor_department = doctor_department_result.scalar_one_or_none()

        if doctor_department is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Doctor is not actively assigned to the selected department.",
            )

    # 5. Check for an existing active assignment.
    existing_result = await db.execute(
        select(PatientAssignment).where(
            PatientAssignment.organization_id == organization_id,
            PatientAssignment.patient_id == payload.patient_id,
            PatientAssignment.doctor_id == payload.doctor_id,
            PatientAssignment.status == "active",
        )
    )

    if existing_result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This patient is already actively assigned to this doctor.",
        )

    # 6. Create assignment.
    assignment = PatientAssignment(
        organization_id=organization_id,
        patient_id=payload.patient_id,
        doctor_id=payload.doctor_id,
        department_id=payload.department_id,
        assigned_by_user_id=current_user.id,
        status="active",
    )

    db.add(assignment)

    try:
        await db.commit()
        await db.refresh(assignment)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active assignment already exists or the assignment conflicts with a database constraint.",
        )

    return assignment



@router.get(
    "/me/patients",
    response_model=list[PatientAssignmentDetailResponse],
)
async def get_my_assigned_patients(
    current_user: Annotated[User, Depends(get_current_active_user)],
    organization: Annotated[
        OrganizationContext,
        Depends(require_organization_roles("doctor")),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Return patients actively assigned to the authenticated doctor."""

    organization_id = organization.organization_id

    statement = (
        select(
            PatientAssignment,
            User.full_name.label("patient_name"),
            Department.name.label("department_name"),
        )
        .join(
            User,
            User.id == PatientAssignment.patient_id,
        )
        .outerjoin(
            Department,
            Department.id == PatientAssignment.department_id,
        )
        .where(
            PatientAssignment.organization_id == organization_id,
            PatientAssignment.doctor_id == current_user.id,
            PatientAssignment.status == "active",
            User.is_active.is_(True),
        )
        .order_by(PatientAssignment.assigned_at.desc())
    )

    result = await db.execute(statement)
    rows = result.all()

    assignments = []

    for assignment, patient_name, department_name in rows:
        assignments.append(
            PatientAssignmentDetailResponse(
                id=assignment.id,
                organization_id=assignment.organization_id,
                patient_id=assignment.patient_id,
                doctor_id=assignment.doctor_id,
                department_id=assignment.department_id,
                assigned_by_user_id=assignment.assigned_by_user_id,
                status=assignment.status,
                assigned_at=assignment.assigned_at,
                ended_at=assignment.ended_at,
                patient_name=patient_name,
                doctor_name=current_user.full_name,
                department_name=department_name,
            )
        )

    return assignments



@router.get(
    "",
    response_model=list[PatientAssignmentDetailResponse],
)
async def list_patient_assignments(
    organization: Annotated[
        OrganizationContext,
        Depends(require_organization_roles("hospital_admin")),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List patient-doctor assignments within the selected hospital."""

    organization_id = organization.organization_id

    statement = (
        select(
            PatientAssignment,
            User.full_name.label("patient_name"),
            Department.name.label("department_name"),
        )
        .join(
            User,
            User.id == PatientAssignment.patient_id,
        )
        .outerjoin(
            Department,
            Department.id == PatientAssignment.department_id,
        )
        .where(
            PatientAssignment.organization_id == organization_id,
        )
        .order_by(PatientAssignment.assigned_at.desc())
    )

    result = await db.execute(statement)
    rows = result.all()

    assignments = []

    for assignment, patient_name, department_name in rows:
        # Retrieve doctor name separately to avoid joining users twice
        # without explicit aliases.
        doctor_result = await db.execute(
            select(User.full_name).where(
                User.id == assignment.doctor_id
            )
        )
        doctor_name = doctor_result.scalar_one_or_none()

        assignments.append(
            PatientAssignmentDetailResponse(
                id=assignment.id,
                organization_id=assignment.organization_id,
                patient_id=assignment.patient_id,
                doctor_id=assignment.doctor_id,
                department_id=assignment.department_id,
                assigned_by_user_id=assignment.assigned_by_user_id,
                status=assignment.status,
                assigned_at=assignment.assigned_at,
                ended_at=assignment.ended_at,
                patient_name=patient_name,
                doctor_name=doctor_name,
                department_name=department_name,
            )
        )

    return assignments



@router.patch(
    "/{assignment_id}/end",
    response_model=PatientAssignmentResponse,
)
async def end_patient_assignment(
    assignment_id: UUID,
    organization: Annotated[
        OrganizationContext,
        Depends(require_organization_roles("hospital_admin")),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """End an active patient-doctor assignment."""

    result = await db.execute(
        select(PatientAssignment).where(
            PatientAssignment.id == assignment_id,
            PatientAssignment.organization_id == organization.organization_id,
        )
    )

    assignment = result.scalar_one_or_none()

    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient assignment not found in this hospital.",
        )

    if assignment.status != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot end an assignment with status '{assignment.status}'.",
        )

    assignment.status = "ended"
    assignment.ended_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(assignment)

    return assignment



@router.patch(
    "/{assignment_id}/revoke",
    response_model=PatientAssignmentResponse,
)
async def revoke_patient_assignment(
    assignment_id: UUID,
    organization: Annotated[
        OrganizationContext,
        Depends(require_organization_roles("hospital_admin")),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Revoke an active patient-doctor assignment."""

    result = await db.execute(
        select(PatientAssignment).where(
            PatientAssignment.id == assignment_id,
            PatientAssignment.organization_id == organization.organization_id,
        )
    )

    assignment = result.scalar_one_or_none()

    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient assignment not found in this hospital.",
        )

    if assignment.status != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot revoke an assignment with status '{assignment.status}'.",
        )

    assignment.status = "revoked"
    assignment.ended_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(assignment)

    return assignment



