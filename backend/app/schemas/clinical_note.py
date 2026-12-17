
"""Clinical note schemas for patient medical records."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.clinical_note import ClinicalNoteType


class ClinicalNoteCreate(BaseModel):
    """Request schema for creating a clinical note."""

    patient_id: UUID

    note_type: ClinicalNoteType = ClinicalNoteType.PROGRESS

    content: str = Field(..., min_length=1)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        """Reject empty or whitespace-only clinical notes."""

        value = value.strip()

        if not value:
            raise ValueError("Clinical note content cannot be empty")

        return value


class ClinicalNoteResponse(BaseModel):
    """Response schema for a clinical note."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID
    doctor_id: UUID
    organization_id: UUID

    patient_name: str
    doctor_name: str

    note_type: ClinicalNoteType
    content: str
    created_at: datetime
