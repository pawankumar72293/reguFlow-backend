"""add zango workflow fields and audit logs

Revision ID: d4e8b12a9c03
Revises: c7a91e4f2b10
Create Date: 2026-12-11 11:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4e8b12a9c03"
down_revision: Union[str, Sequence[str], None] = "c7a91e4f2b10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add obligation human-review fields, gov doc linking, org license scope, policy amendment draft, and audit_logs."""
    op.alter_column("obligations", "document_id", existing_type=sa.Integer(), nullable=True)
    op.alter_column("obligations", "source_chunk_id", existing_type=sa.Integer(), nullable=True)

    op.add_column(
        "obligations",
        sa.Column(
            "regulatory_document_id",
            sa.Integer(),
            sa.ForeignKey("regulatory_documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_obligations_regulatory_document_id",
        "obligations",
        ["regulatory_document_id"],
    )
    op.add_column("obligations", sa.Column("regulator_code", sa.String(length=100), nullable=True))
    op.add_column("obligations", sa.Column("jurisdiction", sa.String(length=100), nullable=True))
    op.add_column("obligations", sa.Column("source_reference_label", sa.String(length=255), nullable=True))
    op.add_column("obligations", sa.Column("ai_explanation", sa.Text(), nullable=True))
    op.add_column("obligations", sa.Column("review_comment", sa.Text(), nullable=True))
    op.add_column(
        "obligations",
        sa.Column(
            "reviewed_by_user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "obligations",
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.add_column("organizations", sa.Column("regulated_scope", sa.Text(), nullable=True))
    op.add_column("policy_mappings", sa.Column("suggested_amendment", sa.Text(), nullable=True))

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "organization_id",
            sa.Integer(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_name", sa.String(length=150), nullable=False),
        sa.Column("actor_role", sa.String(length=100), nullable=False),
        sa.Column("action", sa.String(length=150), nullable=False),
        sa.Column("resource_type", sa.String(length=80), nullable=False),
        sa.Column("resource_id", sa.Integer(), nullable=True),
        sa.Column("resource_name", sa.String(length=300), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_audit_logs_organization_id", "audit_logs", ["organization_id"])


def downgrade() -> None:
    """Revert Zango workflow additions."""
    op.drop_index("ix_audit_logs_organization_id", table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_column("policy_mappings", "suggested_amendment")
    op.drop_column("organizations", "regulated_scope")

    op.drop_column("obligations", "reviewed_at")
    op.drop_column("obligations", "reviewed_by_user_id")
    op.drop_column("obligations", "review_comment")
    op.drop_column("obligations", "ai_explanation")
    op.drop_column("obligations", "source_reference_label")
    op.drop_column("obligations", "jurisdiction")
    op.drop_column("obligations", "regulator_code")
    op.drop_index("ix_obligations_regulatory_document_id", table_name="obligations")
    op.drop_column("obligations", "regulatory_document_id")

    op.alter_column("obligations", "source_chunk_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("obligations", "document_id", existing_type=sa.Integer(), nullable=False)
