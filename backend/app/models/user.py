"""User and Role models."""

import enum
from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
    JSON,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Role(str, enum.Enum):
    """User roles in the system."""

    PATIENT = "patient"
    DOCTOR = "doctor"
    HOSPITAL_ADMIN = "hospital_admin"
    SYSTEM_ADMIN = "system_admin"


class User(Base):
    """User account model."""

    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[Role] = mapped_column(
        Enum(
            Role,
            native_enum=False,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        default=Role.PATIENT,
        nullable=False,
        index=True,
    )
    organization_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(default=False, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    
    # Relationships
    organization: Mapped["Organization"] = relationship(
        back_populates="users",
        lazy="selectin",
    )
    conversations: Mapped[list["Conversation"]] = relationship(
        back_populates="user",
        lazy="selectin",
    )
    messages: Mapped[list["Message"]] = relationship(
        back_populates="user",
        lazy="selectin",
    )
    documents: Mapped[list["Document"]] = relationship(
        back_populates="uploaded_by_user",
        lazy="selectin",
    )
    audit_logs: Mapped[list["AuditLog"]] = relationship(
        back_populates="user",
        lazy="selectin",
    )
    # Relationships
    
    organization: Mapped["Organization"] = relationship(
        back_populates="users",
        lazy="selectin",
    )

    conversations: Mapped[list["Conversation"]] = relationship(
        back_populates="user",
        lazy="selectin",
    )

    messages: Mapped[list["Message"]] = relationship(
        back_populates="user",
        lazy="selectin",
    )

    documents: Mapped[list["Document"]] = relationship(
        back_populates="uploaded_by_user",
        lazy="selectin",
    )

    audit_logs: Mapped[list["AuditLog"]] = relationship(
        back_populates="user",
        lazy="selectin",
    )

    medications: Mapped[list["Medication"]] = relationship(
        back_populates="patient",
        foreign_keys="Medication.patient_id",
        lazy="selectin",
    )
    # ... keep the rest of your existing relationships

    __table_args__ = (
        Index("ix_users_email_active", "email", "is_active"),
        Index("ix_users_org_role", "organization_id", "role"),
    )


class Organization(Base):
    """Organization/tenant model for multi-tenancy."""

    __tablename__ = "organizations"

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    settings: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    users: Mapped[list["User"]] = relationship(back_populates="organization", lazy="selectin")

    __table_args__ = (
        UniqueConstraint("slug", name="uq_organizations_slug"),
    )