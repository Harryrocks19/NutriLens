"""Add ocr_confidence_components column to scans

Revision ID: c8d3e4f5a6b7
Revises: b7c2d3e4f5a6
Create Date: 2026-12-23 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c8d3e4f5a6b7'
down_revision: Union[str, None] = 'b7c2d3e4f5a6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "scans",
        sa.Column("ocr_confidence_components", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("scans", "ocr_confidence_components")
