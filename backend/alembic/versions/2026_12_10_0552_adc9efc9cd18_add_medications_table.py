
"""Add medications table."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "adc9efc9cd18"
down_revision: Union[str, None] = "20241207_000001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "medications",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("patient_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=True),
        sa.Column("prescribed_by_user_id", sa.UUID(), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("dosage", sa.String(length=100), nullable=False),
        sa.Column("route", sa.String(length=50), nullable=True),
        sa.Column("frequency", sa.String(length=255), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "active",
                "on_hold",
                "discontinued",
                "completed",
                name="medicationstatus",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["prescribed_by_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_medications_org_patient",
        "medications",
        ["organization_id", "patient_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_medications_organization_id"),
        "medications",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_medications_patient_id"),
        "medications",
        ["patient_id"],
        unique=False,
    )
    op.create_index(
        "ix_medications_patient_status",
        "medications",
        ["patient_id", "status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_medications_prescribed_by_user_id"),
        "medications",
        ["prescribed_by_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_medications_status"),
        "medications",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_medications_status"), table_name="medications")
    op.drop_index(
        op.f("ix_medications_prescribed_by_user_id"),
        table_name="medications",
    )
    op.drop_index("ix_medications_patient_status", table_name="medications")
    op.drop_index(op.f("ix_medications_patient_id"), table_name="medications")
    op.drop_index(
        op.f("ix_medications_organization_id"),
        table_name="medications",
    )
    op.drop_index("ix_medications_org_patient", table_name="medications")
    op.drop_table("medications")
