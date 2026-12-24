
"""Hospital-scoped doctor-patient authorization."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.user import User, Role, Organization
from app.models.organization_membership import OrganizationMembership
from app.models.patient_assignment import PatientAssignment


async def verify_doctor_patient_assignment(
    db: AsyncSession,
    doctor_id: UUID,
    patient_id: UUID,
    organization_id: UUID,
) -> UUID:
    """
    Verify that an active doctor is assigned to an active patient
    within an active hospital where both have active memberships.
    """

    PatientUser = aliased(User)
    DoctorUser = aliased(User)

    PatientMembership = aliased(OrganizationMembership)
    DoctorMembership = aliased(OrganizationMembership)

    statement = (
        select(PatientAssignment.patient_id)
        .join(
            PatientUser,
            PatientUser.id == PatientAssignment.patient_id,
        )
        .join(
            PatientMembership,
            PatientMembership.user_id == PatientUser.id,
        )
        .join(
            DoctorUser,
            DoctorUser.id == PatientAssignment.doctor_id,
        )
        .join(
            DoctorMembership,
            DoctorMembership.organization_id
            == PatientAssignment.organization_id,
        )
        .join(
            Organization,
            Organization.id == PatientAssignment.organization_id,
        )
        .where(
            PatientAssignment.patient_id == patient_id,
            PatientAssignment.doctor_id == doctor_id,
            PatientAssignment.organization_id == organization_id,
            PatientAssignment.status == "active",

            PatientUser.role == Role.PATIENT,
            PatientUser.is_active.is_(True),

            PatientMembership.organization_id == organization_id,
            PatientMembership.role == "patient",
            PatientMembership.is_active.is_(True),

            DoctorUser.role == Role.DOCTOR,
            DoctorUser.is_active.is_(True),

            DoctorMembership.user_id == doctor_id,
            DoctorMembership.organization_id == organization_id,
            DoctorMembership.role == "doctor",
            DoctorMembership.is_active.is_(True),

            Organization.is_active.is_(True),
        )
        .limit(1)
    )

    result = await db.execute(statement)
    authorized_patient_id = result.scalar_one_or_none()

    if authorized_patient_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Patient not found or you are not authorized "
                "to access this patient."
            ),
        )

    return authorized_patient_id
