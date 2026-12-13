"""add_trgm_indexes

Revision ID: 99d44b88692f
Revises: 6e4f4c549048
Create Date: 2026-10-21

Adds pg_trgm GIN indexes for fast fuzzy/ILIKE search on:
  - products.name
  - products.brand
  - ingredients.canonical_name
  - ingredient_aliases.alias
"""
from alembic import op

revision = '99d44b88692f'
down_revision = '6e4f4c549048'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # pg_trgm extension is already enabled by infrastructure/postgres/init.sql
    op.execute("CREATE INDEX IF NOT EXISTS ix_trgm_products_name ON products USING GIN (name gin_trgm_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_trgm_products_brand ON products USING GIN (brand gin_trgm_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_trgm_ingredients_name ON ingredients USING GIN (canonical_name gin_trgm_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_trgm_ingredient_aliases ON ingredient_aliases USING GIN (alias gin_trgm_ops)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_trgm_products_name")
    op.execute("DROP INDEX IF EXISTS ix_trgm_products_brand")
    op.execute("DROP INDEX IF EXISTS ix_trgm_ingredients_name")
    op.execute("DROP INDEX IF EXISTS ix_trgm_ingredient_aliases")
