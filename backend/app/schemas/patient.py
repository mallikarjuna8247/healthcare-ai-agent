"""Patient schemas for doctor dashboard."""

from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic import BaseModel, EmailStr, Field


from app.models.appointment import AppointmentStatus

class PatientCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class PatientResponse(BaseModel):
    """Basic patient account information visible to an assigned doctor."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str | None
    email: str
    is_active: bool
    created_at: datetime


class PatientAppointmentResponse(BaseModel):
    """Appointment information associated with a patient."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    appointment_date: date
    appointment_time: time
    reason: str
    status: AppointmentStatus
    created_at: datetime


class PatientDetailResponse(PatientResponse):
    """Patient account information with appointment history."""

    appointments: list[PatientAppointmentResponse]