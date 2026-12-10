"""add regulatory monitoring and review fields

Revision ID: c7a91e4f2b10
Revises: f348f047701d
Create Date: 2026-12-10 13:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c7a91e4f2b10"
down_revision: Union[str, Sequence[str], None] = "f348f047701d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add monitoring schedule and visual review tracking columns."""
    op.add_column(
        "regulatory_sources",
        sa.Column(
            "check_interval_hours",
            sa.Integer(),
            server_default="6",
            nullable=False,
        ),
    )
    op.add_column(
        "regulatory_sources",
        sa.Column("next_check_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.add_column(
        "regulatory_documents",
        sa.Column("external_doc_id", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "regulatory_documents",
        sa.Column("storage_key", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "regulatory_documents",
        sa.Column(
            "version_number",
            sa.Integer(),
            server_default="1",
            nullable=False,
        ),
    )
    op.add_column(
        "regulatory_documents",
        sa.Column(
            "manual_review_required",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "regulatory_documents",
        sa.Column("review_reason", sa.Text(), nullable=True),
    )
    op.add_column(
        "regulatory_documents",
        sa.Column("extracted_assets", sa.Text(), nullable=True),
    )
    op.create_index(
        op.f("ix_regulatory_documents_external_doc_id"),
        "regulatory_documents",
        ["external_doc_id"],
        unique=False,
    )


def downgrade() -> None:
    """Revert monitoring schedule and visual review tracking columns."""
    op.drop_index(
        op.f("ix_regulatory_documents_external_doc_id"),
        table_name="regulatory_documents",
    )
    op.drop_column("regulatory_documents", "extracted_assets")
    op.drop_column("regulatory_documents", "review_reason")
    op.drop_column("regulatory_documents", "manual_review_required")
    op.drop_column("regulatory_documents", "version_number")
    op.drop_column("regulatory_documents", "storage_key")
    op.drop_column("regulatory_documents", "external_doc_id")
    op.drop_column("regulatory_sources", "next_check_at")
    op.drop_column("regulatory_sources", "check_interval_hours")
