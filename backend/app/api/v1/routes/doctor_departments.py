"""Hospital-scoped doctor-department assignment APIs."""

from typing import Annotated
from uuid import UUID
from app.security.auth import get_current_active_user

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.department import Department
from app.models.doctor_department import DoctorDepartment
from app.models.organization_membership import OrganizationMembership
from app.models.user import User
from app.schemas.doctor_department import (
    DoctorDepartmentCreate,
    DoctorDepartmentResponse,
    DoctorDepartmentUpdate,
)
from app.security.organization_context import (
    OrganizationContext,
    require_organization_roles,
    get_current_organization,
)

router = APIRouter()

HospitalAdmin = Annotated[
    OrganizationContext,
    Depends(require_organization_roles("hospital_admin")),
]

DoctorUser = Annotated[
    User,
    Depends(lambda: None),
]


async def get_active_department(
    department_id: UUID,
    organization_id: UUID,
    db: AsyncSession,
) -> Department:
    result = await db.execute(
        select(Department).where(
            Department.id == department_id,
            Department.organization_id == organization_id,
            Department.is_active.is_(True),
        )
    )

    department = result.scalar_one_or_none()

    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )

    return department


async def get_active_doctor(
    doctor_id: UUID,
    organization_id: UUID,
    db: AsyncSession,
) -> User:
    # Lock the doctor row to serialize assignment changes for this doctor.
    result = await db.execute(
        select(User)
        .where(
            User.id == doctor_id,
            User.is_active.is_(True),
        )
        .with_for_update()
    )

    doctor = result.scalar_one_or_none()

    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found or inactive.",
        )

    membership_result = await db.execute(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == doctor_id,
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.role == "doctor",
            OrganizationMembership.is_active.is_(True),
        )
    )

    if membership_result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The selected user is not an active doctor in this hospital.",
        )

    return doctor


def build_response(
    assignment: DoctorDepartment,
    doctor: User,
) -> DoctorDepartmentResponse:
    return DoctorDepartmentResponse(
        id=assignment.id,
        organization_id=assignment.organization_id,
        department_id=assignment.department_id,
        doctor_id=assignment.doctor_id,
        doctor_name=doctor.full_name,
        doctor_email=doctor.email,
        is_primary=assignment.is_primary,
        is_active=assignment.is_active,
        assigned_at=assignment.assigned_at,
    )


@router.post(
    "/departments/{department_id}/doctors",
    response_model=DoctorDepartmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def assign_doctor_to_department(
    department_id: UUID,
    payload: DoctorDepartmentCreate,
    organization: HospitalAdmin,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Assign an active hospital doctor to a department."""

    await get_active_department(
        department_id,
        organization.organization_id,
        db,
    )

    doctor = await get_active_doctor(
        payload.doctor_id,
        organization.organization_id,
        db,
    )

    result = await db.execute(
        select(DoctorDepartment).where(
            DoctorDepartment.organization_id == organization.organization_id,
            DoctorDepartment.department_id == department_id,
            DoctorDepartment.doctor_id == doctor.id,
        )
    )

    assignment = result.scalar_one_or_none()

    if assignment is not None and assignment.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Doctor is already assigned to this department.",
        )

    # Only one active primary department per doctor per hospital.
    if payload.is_primary:
        await db.execute(
            update(DoctorDepartment)
            .where(
                DoctorDepartment.organization_id == organization.organization_id,
                DoctorDepartment.doctor_id == doctor.id,
                DoctorDepartment.is_active.is_(True),
            )
            .values(is_primary=False)
        )

    if assignment is not None:
        # Reactivate an existing row rather than violating its unique constraint.
        assignment.is_active = True
        assignment.is_primary = payload.is_primary
    else:
        assignment = DoctorDepartment(
            organization_id=organization.organization_id,
            department_id=department_id,
            doctor_id=doctor.id,
            is_primary=payload.is_primary,
            is_active=True,
        )
        db.add(assignment)

    await db.commit()
    await db.refresh(assignment)

    return build_response(assignment, doctor)


@router.get(
    "/departments/{department_id}/doctors",
    response_model=list[DoctorDepartmentResponse],
)
async def list_department_doctors(
    department_id: UUID,
    organization: HospitalAdmin,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List active doctors assigned to a hospital department."""

    await get_active_department(
        department_id,
        organization.organization_id,
        db,
    )

    result = await db.execute(
        select(DoctorDepartment, User)
        .join(User, User.id == DoctorDepartment.doctor_id)
        .where(
            DoctorDepartment.organization_id == organization.organization_id,
            DoctorDepartment.department_id == department_id,
            DoctorDepartment.is_active.is_(True),
            User.is_active.is_(True),
        )
        .order_by(DoctorDepartment.is_primary.desc(), User.full_name)
    )

    return [
        build_response(assignment, doctor)
        for assignment, doctor in result.all()
    ]


@router.get(
    "/doctors/me/departments",
    response_model=list[DoctorDepartmentResponse],
)
async def list_my_departments(
    current_user: Annotated[User, Depends(get_current_active_user)],
    organization: Annotated[
        OrganizationContext,
        Depends(get_current_organization),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List departments assigned to the authenticated doctor."""

    # This endpoint is restricted to doctor memberships.
    if organization.role != "doctor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only doctors can view their department assignments.",
        )

    result = await db.execute(
        select(DoctorDepartment, User)
        .join(User, User.id == DoctorDepartment.doctor_id)
        .where(
            DoctorDepartment.organization_id == organization.organization_id,
            DoctorDepartment.doctor_id == current_user.id,
            DoctorDepartment.is_active.is_(True),
        )
        .order_by(DoctorDepartment.is_primary.desc())
    )

    return [
        build_response(assignment, doctor)
        for assignment, doctor in result.all()
    ]


@router.patch(
    "/departments/{department_id}/doctors/{doctor_id}",
    response_model=DoctorDepartmentResponse,
)
async def update_doctor_department(
    department_id: UUID,
    doctor_id: UUID,
    payload: DoctorDepartmentUpdate,
    organization: HospitalAdmin,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update whether a department is the doctor's primary department."""

    await get_active_department(
        department_id,
        organization.organization_id,
        db,
    )

    doctor = await get_active_doctor(
        doctor_id,
        organization.organization_id,
        db,
    )

    result = await db.execute(
        select(DoctorDepartment).where(
            DoctorDepartment.organization_id == organization.organization_id,
            DoctorDepartment.department_id == department_id,
            DoctorDepartment.doctor_id == doctor_id,
            DoctorDepartment.is_active.is_(True),
        )
    )

    assignment = result.scalar_one_or_none()

    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active doctor-department assignment not found.",
        )

    if payload.is_primary:
        await db.execute(
            update(DoctorDepartment)
            .where(
                DoctorDepartment.organization_id == organization.organization_id,
                DoctorDepartment.doctor_id == doctor_id,
                DoctorDepartment.is_active.is_(True),
            )
            .values(is_primary=False)
        )

    assignment.is_primary = payload.is_primary

    await db.commit()
    await db.refresh(assignment)

    return build_response(assignment, doctor)


@router.delete(
    "/departments/{department_id}/doctors/{doctor_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_doctor_from_department(
    department_id: UUID,
    doctor_id: UUID,
    organization: HospitalAdmin,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Deactivate a doctor-department assignment."""

    await get_active_department(
        department_id,
        organization.organization_id,
        db,
    )

    await get_active_doctor(
        doctor_id,
        organization.organization_id,
        db,
    )

    result = await db.execute(
        select(DoctorDepartment).where(
            DoctorDepartment.organization_id == organization.organization_id,
            DoctorDepartment.department_id == department_id,
            DoctorDepartment.doctor_id == doctor_id,
            DoctorDepartment.is_active.is_(True),
        )
    )

    assignment = result.scalar_one_or_none()

    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active doctor-department assignment not found.",
        )

    assignment.is_active = False
    assignment.is_primary = False

    await db.commit()