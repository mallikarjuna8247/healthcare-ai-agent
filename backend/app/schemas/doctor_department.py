"""Doctor-department assignment schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DoctorDepartmentCreate(BaseModel):
    doctor_id: UUID
    is_primary: bool = False


class DoctorDepartmentUpdate(BaseModel):
    is_primary: bool


class DoctorDepartmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    department_id: UUID
    doctor_id: UUID
    doctor_name: str | None
    doctor_email: str
    is_primary: bool
    is_active: bool
    assigned_at: datetime