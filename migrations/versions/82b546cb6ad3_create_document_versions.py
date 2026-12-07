"""create document versions

Revision ID: 82b546cb6ad3
Revises: aa913af8c2b0
Create Date: 2026-11-21 22:34:16.912262

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '82b546cb6ad3'
down_revision: Union[str, Sequence[str], None] = 'aa913af8c2b0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('document_versions', sa.Column('content', sa.Text(), nullable=True))
    op.add_column('document_versions', sa.Column('content_hash', sa.String(length=64), nullable=True))
    op.add_column('document_versions', sa.Column('change_type', sa.String(length=30), server_default='initial', nullable=True))
    op.alter_column('document_versions', 'storage_key', existing_type=sa.String(length=100), nullable=True)
    op.alter_column('document_versions', 'checksum', existing_type=sa.String(length=64), nullable=True)
    op.alter_column('document_versions', 'file_size', existing_type=sa.BigInteger(), nullable=True)
    op.alter_column('document_versions', 'uploaded_by_user_id', existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column('document_versions', 'uploaded_by_user_id', existing_type=sa.Integer(), nullable=False)
    op.alter_column('document_versions', 'file_size', existing_type=sa.BigInteger(), nullable=False)
    op.alter_column('document_versions', 'checksum', existing_type=sa.String(length=64), nullable=False)
    op.alter_column('document_versions', 'storage_key', existing_type=sa.String(length=100), nullable=False)
    op.drop_column('document_versions', 'change_type')
    op.drop_column('document_versions', 'content_hash')
    op.drop_column('document_versions', 'content')
