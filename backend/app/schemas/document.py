"""Document schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


class DocumentUpload(BaseModel):
    """Document upload response (pre-signed URL)."""

    upload_url: str
    document_id: UUID
    expires_in: int


class DocumentResponse(BaseModel):
    """Document response."""

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
    )

    id: UUID
    uploaded_by_user_id: UUID
    organization_id: UUID | None
    patient_id: UUID | None
    filename: str
    original_filename: str
    content_type: str
    file_size: int
    status: str
    document_type: str | None
    specialty: str | None
    language: str
    page_count: int | None
    chunk_count: int
    embedded_count: int

    error_message: str | None

    metadata: dict[str, Any] = Field(
        default_factory=dict,
        validation_alias="meta",
        serialization_alias="metadata",
    )

    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class DocumentStatusResponse(BaseModel):
    """Document processing status."""

    id: UUID
    status: str
    chunk_count: int
    embedded_count: int
    error_message: str | None
    progress: float  # 0.0 to 1.0