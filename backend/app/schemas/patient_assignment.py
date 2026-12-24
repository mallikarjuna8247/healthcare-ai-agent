
"""Schemas for hospital patient-doctor assignments."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PatientAssignmentCreateRequest(BaseModel):
    """Request to assign a patient to a doctor."""

    patient_id: UUID
    doctor_id: UUID
    department_id: UUID | None = None


class PatientAssignmentResponse(BaseModel):
    """Patient-doctor assignment details."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    patient_id: UUID
    doctor_id: UUID
    department_id: UUID | None
    assigned_by_user_id: UUID
    status: Literal["active", "ended", "revoked"]
    assigned_at: datetime
    ended_at: datetime | None


class PatientAssignmentDetailResponse(PatientAssignmentResponse):
    """Assignment details with readable names."""

    patient_name: str | None = None
    doctor_name: str | None = None
    department_name: str | None = None
