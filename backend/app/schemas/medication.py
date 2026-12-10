
"""Medication schemas for patient medication management."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.medication import MedicationStatus


class MedicationCreate(BaseModel):
    """Request schema for creating a medication."""

    name: str = Field(..., min_length=1, max_length=255)
    dosage: str = Field(..., min_length=1, max_length=100)
    route: str | None = Field(None, max_length=50)
    frequency: str = Field(..., min_length=1, max_length=255)
    instructions: str | None = None
    start_date: date
    end_date: date | None = None
    status: MedicationStatus = MedicationStatus.ACTIVE

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("End date cannot be before start date")
        return self


class MedicationUpdate(BaseModel):
    """Request schema for updating a medication."""

    name: str | None = Field(None, min_length=1, max_length=255)
    dosage: str | None = Field(None, min_length=1, max_length=100)
    route: str | None = Field(None, max_length=50)
    frequency: str | None = Field(None, min_length=1, max_length=255)
    instructions: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: MedicationStatus | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date and self.end_date:
            if self.end_date < self.start_date:
                raise ValueError("End date cannot be before start date")
        return self


class MedicationResponse(BaseModel):
    """Response schema for a medication."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    organization_id: UUID | None
    prescribed_by_user_id: UUID | None
    name: str
    dosage: str
    route: str | None
    frequency: str
    instructions: str | None
    start_date: date
    end_date: date | None
    status: MedicationStatus
    created_at: datetime
    updated_at: datetime
