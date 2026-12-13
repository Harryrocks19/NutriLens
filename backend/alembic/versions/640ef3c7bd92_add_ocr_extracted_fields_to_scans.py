"""Add OCR extracted fields to scans

Revision ID: 640ef3c7bd92
Revises: a1b2c3d4e5f6
Create Date: 2026-12-13 15:21:24.670348

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '640ef3c7bd92'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("scans", sa.Column("ocr_product_name", sa.String(length=300), nullable=True))
    op.add_column("scans", sa.Column("ocr_brand", sa.String(length=200), nullable=True))
    op.add_column("scans", sa.Column("ocr_nutrition_raw", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("scans", "ocr_nutrition_raw")
    op.drop_column("scans", "ocr_brand")
    op.drop_column("scans", "ocr_product_name")
