
"""Department schemas for hospital management."""

from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class DepartmentCreate(BaseModel):
    """Schema for creating a hospital department."""

    name: str = Field(..., min_length=2, max_length=150)
    code: str | None = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def normalize_fields(self):
        self.name = self.name.strip()

        if not self.name:
            raise ValueError("Department name cannot be empty")

        if self.code is not None:
            self.code = self.code.strip() or None

        return self


class DepartmentUpdate(BaseModel):
    """Schema for updating a hospital department."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    code: str | None = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def validate_fields(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        if "name" in self.model_fields_set:
            if self.name is None or not self.name.strip():
                raise ValueError("Department name cannot be empty")

            self.name = self.name.strip()

        if "code" in self.model_fields_set and self.code is not None:
            self.code = self.code.strip() or None

        return self


class DepartmentResponse(BaseModel):
    """Schema for returning department details."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    code: str | None
    is_active: bool
    created_at: datetime
