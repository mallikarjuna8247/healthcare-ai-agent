
"""Hospital-scoped department management endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.department import Department
from app.schemas.department import (
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
)
from app.security.organization_context import (
    OrganizationContext,
    require_organization_roles,
)


router = APIRouter()


# Hospital administrator permissions
HospitalAdmin = Annotated[
    OrganizationContext,
    Depends(require_organization_roles("hospital_admin")),
]


# Hospital administrator and doctor permissions
HospitalReader = Annotated[
    OrganizationContext,
    Depends(
        require_organization_roles(
            "hospital_admin",
            "doctor",
        )
    ),
]


async def get_department_or_404(
    department_id: UUID,
    organization_id: UUID,
    db: AsyncSession,
) -> Department:
    """Retrieve an active department belonging to the selected hospital."""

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


@router.post(
    "",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_department(
    payload: DepartmentCreate,
    organization: HospitalAdmin,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Create a department inside the authenticated hospital."""

    conditions = [
        Department.name == payload.name,
    ]

    if payload.code is not None:
        conditions.append(
            Department.code == payload.code,
        )

    existing = await db.execute(
        select(Department.id).where(
            Department.organization_id == organization.organization_id,
            or_(*conditions),
        )
    )

    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this name or code already exists.",
        )

    department = Department(
        organization_id=organization.organization_id,
        name=payload.name,
        code=payload.code,
    )

    db.add(department)

    try:
        await db.commit()
        await db.refresh(department)

    except IntegrityError as exc:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this name or code already exists.",
        ) from exc

    return department


@router.get(
    "",
    response_model=list[DepartmentResponse],
)
async def list_departments(
    organization: HospitalReader,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List active departments belonging to the selected hospital."""

    result = await db.execute(
        select(Department)
        .where(
            Department.organization_id == organization.organization_id,
            Department.is_active.is_(True),
        )
        .order_by(Department.name)
    )

    return result.scalars().all()


@router.get(
    "/{department_id}",
    response_model=DepartmentResponse,
)
async def get_department(
    department_id: UUID,
    organization: HospitalReader,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Retrieve one department belonging to the selected hospital."""

    department = await get_department_or_404(
        department_id=department_id,
        organization_id=organization.organization_id,
        db=db,
    )

    return department


@router.patch(
    "/{department_id}",
    response_model=DepartmentResponse,
)
async def update_department(
    department_id: UUID,
    payload: DepartmentUpdate,
    organization: HospitalAdmin,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Update a department belonging to the selected hospital."""

    department = await get_department_or_404(
        department_id=department_id,
        organization_id=organization.organization_id,
        db=db,
    )

    updates = payload.model_dump(exclude_unset=True)

    for field, value in updates.items():
        setattr(department, field, value)

    try:
        await db.commit()
        await db.refresh(department)

    except IntegrityError as exc:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this name or code already exists.",
        ) from exc

    return department


@router.delete(
    "/{department_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def deactivate_department(
    department_id: UUID,
    organization: HospitalAdmin,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Deactivate a department without deleting historical records."""

    department = await get_department_or_404(
        department_id=department_id,
        organization_id=organization.organization_id,
        db=db,
    )

    department.is_active = False

    await db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
