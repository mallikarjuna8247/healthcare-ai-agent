
"""Create clinical notes table."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers.
revision: str = "7d91c2a4e6f8"
down_revision: Union[str, None] = "c528721f92d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "clinical_notes",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("patient_id", sa.UUID(), nullable=False),
        sa.Column("doctor_id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("note_type", sa.String(length=12), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"],
            ["users.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_clinical_notes_org_patient_created",
        "clinical_notes",
        ["organization_id", "patient_id", "created_at"],
    )

    op.create_index(
        "ix_clinical_notes_doctor_patient",
        "clinical_notes",
        ["doctor_id", "patient_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_clinical_notes_doctor_patient",
        table_name="clinical_notes",
    )

    op.drop_index(
        "ix_clinical_notes_org_patient_created",
        table_name="clinical_notes",
    )

    op.drop_table("clinical_notes")
