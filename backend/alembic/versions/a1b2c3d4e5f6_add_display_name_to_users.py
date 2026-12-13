"""add display_name to users

Revision ID: a1b2c3d4e5f6
Revises: 99d44b88692f
Create Date: 2025-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

revision = 'a1b2c3d4e5f6'
down_revision = '99d44b88692f'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('display_name', sa.String(100), nullable=True))


def downgrade() -> None:
    op.drop_column('users', 'display_name')
