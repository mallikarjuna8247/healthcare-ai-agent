"""Patient schemas for doctor dashboard."""

from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.appointment import AppointmentStatus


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