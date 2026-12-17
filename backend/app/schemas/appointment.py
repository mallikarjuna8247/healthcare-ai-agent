"""Appointment schemas for patient appointment management."""

from datetime import date, datetime, time
from uuid import UUID

from pydantic import AliasPath, BaseModel, ConfigDict, Field, model_validator

from app.models.appointment import AppointmentStatus

class DoctorListResponse(BaseModel):
    """Doctor details available for appointment booking."""

    id: UUID
    full_name: str | None
    email: str


class AppointmentCreate(BaseModel):
    """Request schema for creating an appointment."""

    appointment_date: date
    appointment_time: time
    reason: str = Field(..., min_length=1, max_length=500)
    notes: str | None = None
    doctor_id: UUID | None = None

    @model_validator(mode="after")
    def validate_appointment_date(self):
        if self.appointment_date < date.today():
            raise ValueError("Appointment date cannot be in the past")
        return self


class AppointmentUpdate(BaseModel):
    """Request schema for patient-editable appointment fields."""

    appointment_date: date | None = None
    appointment_time: time | None = None
    reason: str | None = Field(None, min_length=1, max_length=500)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_appointment_date(self):
        # These fields may be omitted, but cannot explicitly be null.
        required_fields = (
            "appointment_date",
            "appointment_time",
            "reason",
        )

        for field in required_fields:
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")

        # Appointment dates cannot be in the past.
        if (
            self.appointment_date is not None
            and self.appointment_date < date.today()
        ):
            raise ValueError("Appointment date cannot be in the past")

        return self


class AppointmentStatusUpdate(BaseModel):
    """Request schema for authorized appointment status changes."""

    status: AppointmentStatus


class AppointmentAssign(BaseModel):
    """Request schema for assigning an appointment to a doctor."""

    doctor_id: UUID


class AppointmentResponse(BaseModel):
    """Response schema for an appointment."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    patient_name: str | None = Field(
        default=None,
        validation_alias=AliasPath("patient", "full_name"),
    )
    organization_id: UUID | None
    doctor_id: UUID | None
    appointment_date: date
    appointment_time: time
    reason: str
    notes: str | None
    status: AppointmentStatus
    created_at: datetime
    updated_at: datetime
