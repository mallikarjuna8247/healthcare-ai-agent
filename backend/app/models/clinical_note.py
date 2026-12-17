
"""Clinical note model for patient medical records."""

import enum
from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ClinicalNoteType(str, enum.Enum):
    """Types of clinical notes."""

    PROGRESS = "progress"
    DISCHARGE = "discharge"
    CONSULTATION = "consultation"
    PROCEDURE = "procedure"


class ClinicalNote(Base):
    """Clinical note recorded by a doctor for a patient."""

    __tablename__ = "clinical_notes"

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    patient_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    doctor_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    organization_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )

    note_type: Mapped[ClinicalNoteType] = mapped_column(
        Enum(
            ClinicalNoteType,
            name="clinicalnotetype",
            native_enum=False,
            values_callable=lambda enum_class: [
                item.value for item in enum_class
            ],
        ),
        nullable=False,
        default=ClinicalNoteType.PROGRESS,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    patient: Mapped["User"] = relationship(
        "User",
        foreign_keys=[patient_id],
        lazy="selectin",
    )

    doctor: Mapped["User"] = relationship(
        "User",
        foreign_keys=[doctor_id],
        lazy="selectin",
    )

    __table_args__ = (
        Index(
            "ix_clinical_notes_org_patient_created",
            "organization_id",
            "patient_id",
            "created_at",
        ),
        Index(
            "ix_clinical_notes_doctor_patient",
            "doctor_id",
            "patient_id",
        ),
    )
