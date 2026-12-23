"""Create token_blocklist table

Revision ID: 99925975a495
Revises: 640ef3c7bd92
Create Date: 2026-12-19 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '99925975a495'
down_revision: Union[str, None] = '640ef3c7bd92'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'token_blocklist',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('jti', sa.String(36), nullable=False, unique=True, index=True),
        sa.Column('user_id', sa.String(36), nullable=True, index=True),
        sa.Column('token_type', sa.String(20), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, index=True),
    )


def downgrade() -> None:
    op.drop_index('ix_token_blocklist_updated_at', table_name='token_blocklist')
    op.drop_index('ix_token_blocklist_created_at', table_name='token_blocklist')
    op.drop_index('ix_token_blocklist_jti', table_name='token_blocklist')
    op.drop_index('ix_token_blocklist_user_id', table_name='token_blocklist')
    op.drop_table('token_blocklist')
