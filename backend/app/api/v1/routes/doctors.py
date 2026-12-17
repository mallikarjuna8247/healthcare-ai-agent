
"""Doctor listing endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User, Role
from app.schemas.appointment import DoctorListResponse
from app.security.auth import get_current_active_user

router = APIRouter()


@router.get("", response_model=list[DoctorListResponse])
async def list_doctors(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List active doctors belonging to the patient's organization."""

    if current_user.role != Role.PATIENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only patients can view doctors for appointment booking",
        )

    if current_user.organization_id is None:
        return []

    query = (
        select(User)
        .where(
            User.role == Role.DOCTOR,
            User.organization_id == current_user.organization_id,
            User.is_active.is_(True),
        )
        .order_by(User.full_name, User.email)
    )

    result = await db.execute(query)
    doctors = result.scalars().all()

    return [
        DoctorListResponse(
            id=doctor.id,
            full_name=doctor.full_name,
            email=doctor.email,
        )
        for doctor in doctors
    ]
