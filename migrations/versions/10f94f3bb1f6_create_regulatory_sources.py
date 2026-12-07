"""create regulatory sources

Revision ID: 10f94f3bb1f6
Revises: 0c7369b17157
Create Date: 2026-11-21 21:46:34.731304

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '10f94f3bb1f6'
down_revision: Union[str, Sequence[str], None] = '0c7369b17157'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('regulatory_sources', sa.Column('organization_id', sa.Integer(), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=True))
    op.add_column('regulatory_sources', sa.Column('authority', sa.String(length=100), nullable=True))
    op.add_column('regulatory_sources', sa.Column('jurisdiction', sa.String(length=100), nullable=True))
    op.add_column('regulatory_sources', sa.Column('created_by', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True))
    op.alter_column('regulatory_sources', 'regulator_id', existing_type=sa.Integer(), nullable=True)
    op.create_index(op.f('ix_regulatory_sources_organization_id'), 'regulatory_sources', ['organization_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_regulatory_sources_organization_id'), table_name='regulatory_sources')
    op.alter_column('regulatory_sources', 'regulator_id', existing_type=sa.Integer(), nullable=False)
    op.drop_column('regulatory_sources', 'created_by')
    op.drop_column('regulatory_sources', 'jurisdiction')
    op.drop_column('regulatory_sources', 'authority')
    op.drop_column('regulatory_sources', 'organization_id')
