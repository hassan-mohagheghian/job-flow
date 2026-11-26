"""add rejection analysis

Rejection-cause analysis for the Applications context:

- `application.rejection_analyses` — the current AI analysis per application
  (payload + denormalized cause category / summary, optional rejection-message
  snapshot, generated_at). One row per application (unique application_id),
  upserted on re-run.
- `application.applications.rejection_note` — the optional raw rejection
  message (usually pasted from a recruiter email) that grounds the analysis.

Table lives in the ``application`` schema; FK points within the same context
only (rule 15). Idempotent guards keep it safe on a fresh or re-applied DB
(ALEMBIC rule 14).

Revision ID: application_007
Revises: bda0a27563b1
Create Date: 2026-10-30 16:37:37.644860
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "application_007"
down_revision: Union[str, None] = "bda0a27563b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    op.execute("CREATE SCHEMA IF NOT EXISTS application")

    has_table = inspector.has_table("rejection_analyses", schema="application")
    if not has_table:
        op.create_table(
            "rejection_analyses",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("application_id", sa.String(length=36), nullable=False),
            sa.Column("payload", sa.Text(), nullable=False),
            sa.Column("cause_category", sa.String(), nullable=True),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("rejection_note", sa.Text(), nullable=False),
            sa.Column("generated_at", sa.String(), nullable=True),
            sa.Column("created_at", sa.Text(), nullable=False),
            sa.Column("updated_at", sa.Text(), nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.ForeignKeyConstraint(
                ["application_id"],
                ["application.applications.id"],
                name=op.f("fk_rejection_analyses_application_id_applications"),
            ),
            sa.PrimaryKeyConstraint("id", name=op.f("pk_rejection_analyses")),
            sa.UniqueConstraint("application_id", name="uq_rejection_analyses_application_id"),
            schema="application",
        )
    op.create_index(
        op.f("ix_application_rejection_analyses_application_id"),
        "rejection_analyses",
        ["application_id"],
        unique=False,
        schema="application",
    )
    op.create_index(
        op.f("ix_application_rejection_analyses_user_id"),
        "rejection_analyses",
        ["user_id"],
        unique=False,
        schema="application",
    )

    existing_rejection_columns = [
        c["name"] for c in inspector.get_columns("applications", schema="application")
    ]
    if "rejection_note" not in existing_rejection_columns:
        op.add_column(
            "applications",
            sa.Column("rejection_note", sa.Text(), nullable=True),
            schema="application",
        )


def downgrade() -> None:
    op.drop_column("applications", "rejection_note", schema="application")
    op.drop_index(
        op.f("ix_application_rejection_analyses_user_id"),
        table_name="rejection_analyses",
        schema="application",
    )
    op.drop_index(
        op.f("ix_application_rejection_analyses_application_id"),
        table_name="rejection_analyses",
        schema="application",
    )
    op.drop_table("rejection_analyses", schema="application")
