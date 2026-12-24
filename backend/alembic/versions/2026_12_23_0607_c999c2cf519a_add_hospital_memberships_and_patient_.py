
"""Add hospital memberships, departments and patient assignments."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c999c2cf519a"
down_revision: Union[str, None] = "4e95f9532dbd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Hospital-specific user memberships
    op.create_table(
        "organization_memberships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column(
            "joined_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "organization_id",
            "user_id",
            name="uq_org_membership_organization_user",
        ),
        sa.CheckConstraint(
            "role IN ('patient', 'doctor', 'hospital_admin')",
            name="ck_org_membership_role",
        ),
    )

    op.create_index(
        "ix_org_memberships_org_role",
        "organization_memberships",
        ["organization_id", "role"],
    )

    # Backfill memberships from existing user organization assignments.
    # Do not create patient assignments from appointments.
    op.execute(
        sa.text("""
            INSERT INTO organization_memberships
                (id, organization_id, user_id, role, is_active)
            SELECT
                gen_random_uuid(),
                u.organization_id,
                u.id,
                u.role::text,
                TRUE
            FROM users AS u
            WHERE u.organization_id IS NOT NULL
              AND u.role::text IN (
                  'patient',
                  'doctor',
                  'hospital_admin'
              )
            ON CONFLICT (organization_id, user_id) DO NOTHING
        """)
    )

    # 2. Hospital departments
    op.create_table(
        "departments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("code", sa.String(50), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "organization_id",
            "name",
            name="uq_department_organization_name",
        ),
        sa.UniqueConstraint(
            "organization_id",
            "code",
            name="uq_department_organization_code",
        ),
    )

    op.create_index(
        "ix_departments_organization",
        "departments",
        ["organization_id"],
    )

    # 3. Doctor-to-department membership
    op.create_table(
        "doctor_departments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "department_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("departments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "doctor_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "is_primary",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "department_id",
            "doctor_id",
            name="uq_doctor_department",
        ),
    )

    op.create_index(
        "ix_doctor_departments_organization_doctor",
        "doctor_departments",
        ["organization_id", "doctor_id"],
    )

    # 4. Explicit patient assignments.
    # This table intentionally starts empty.
    op.create_table(
        "patient_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "patient_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "doctor_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "department_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("departments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "assigned_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="active",
        ),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "ended_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.CheckConstraint(
            "status IN ('active', 'ended', 'revoked')",
            name="ck_patient_assignment_status",
        ),
    )

    op.create_index(
        "ix_patient_assignments_org_doctor_status",
        "patient_assignments",
        ["organization_id", "doctor_id", "status"],
    )

    op.create_index(
        "ix_patient_assignments_org_patient_status",
        "patient_assignments",
        ["organization_id", "patient_id", "status"],
    )

    op.create_index(
        "uq_patient_assignment_active",
        "patient_assignments",
        ["organization_id", "patient_id", "doctor_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_patient_assignment_active",
        table_name="patient_assignments",
    )
    op.drop_index(
        "ix_patient_assignments_org_patient_status",
        table_name="patient_assignments",
    )
    op.drop_index(
        "ix_patient_assignments_org_doctor_status",
        table_name="patient_assignments",
    )
    op.drop_table("patient_assignments")

    op.drop_index(
        "ix_doctor_departments_organization_doctor",
        table_name="doctor_departments",
    )
    op.drop_table("doctor_departments")

    op.drop_index(
        "ix_departments_organization",
        table_name="departments",
    )
    op.drop_table("departments")

    op.drop_index(
        "ix_org_memberships_org_role",
        table_name="organization_memberships",
    )
    op.drop_table("organization_memberships")
