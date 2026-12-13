"""create_full_schema_v1

Revision ID: 6e4f4c549048
Revises:
Create Date: 2025-08-10

Creates all 26 tables defined in the NutriLens Database & Data Model Specification v1.0.
"""
from alembic import op
import sqlalchemy as sa

revision = '6e4f4c549048'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Users & personalization ───────────────────────────────
    op.create_table(
        'users',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('hashed_password', sa.String(255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_admin', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)

    op.create_table(
        'user_preferences',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dietary_preference', sa.String(50), nullable=True),
        sa.Column('language', sa.String(10), nullable=False, server_default='en'),
        sa.Column('health_goals', sa.Text(), nullable=True),
        sa.Column('avoid_ingredients', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_user_preferences_user_id', 'user_preferences', ['user_id'], unique=True)

    op.create_table(
        'user_goals',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('goal_code', sa.String(50), nullable=False),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_user_goals_user_id', 'user_goals', ['user_id'])

    op.create_table(
        'consents',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('consent_type', sa.String(50), nullable=False),
        sa.Column('version', sa.String(20), nullable=False),
        sa.Column('accepted_at', sa.String(50), nullable=True),
        sa.Column('revoked_at', sa.String(50), nullable=True),
    )
    op.create_index('ix_consents_user_id', 'consents', ['user_id'])

    # ── Products ──────────────────────────────────────────────
    op.create_table(
        'product_categories',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('parent_id', sa.String(36), sa.ForeignKey('product_categories.id', ondelete='SET NULL'), nullable=True),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('slug', sa.String(100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_product_categories_slug', 'product_categories', ['slug'], unique=True)

    op.create_table(
        'products',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('barcode', sa.String(50), nullable=True),
        sa.Column('brand', sa.String(200), nullable=True),
        sa.Column('name', sa.String(300), nullable=False),
        sa.Column('category_id', sa.String(36), sa.ForeignKey('product_categories.id', ondelete='SET NULL'), nullable=True),
        sa.Column('market', sa.String(10), nullable=False, server_default='IN'),
        sa.Column('status', sa.String(20), nullable=False, server_default='active'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_products_barcode', 'products', ['barcode'], unique=True)
    op.create_index('ix_products_name', 'products', ['name'])
    op.create_index('ix_products_category_id', 'products', ['category_id'])

    op.create_table(
        'product_aliases',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('product_id', sa.String(36), sa.ForeignKey('products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('alias', sa.String(300), nullable=False),
        sa.Column('source', sa.String(100), nullable=True),
    )
    op.create_index('ix_product_aliases_product_id', 'product_aliases', ['product_id'])

    op.create_table(
        'product_sources',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('product_id', sa.String(36), sa.ForeignKey('products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source_type', sa.String(50), nullable=False),
        sa.Column('source_ref', sa.Text(), nullable=True),
        sa.Column('captured_at', sa.String(50), nullable=True),
        sa.Column('verified_at', sa.String(50), nullable=True),
    )
    op.create_index('ix_product_sources_product_id', 'product_sources', ['product_id'])

    # ── Ingredients ───────────────────────────────────────────
    op.create_table(
        'ingredients',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('canonical_name', sa.String(300), nullable=False),
        sa.Column('type', sa.String(50), nullable=True),
        sa.Column('function', sa.String(100), nullable=True),
        sa.Column('ins_code', sa.String(20), nullable=True),
        sa.Column('reference', sa.String(200), nullable=True),
        sa.Column('explanation', sa.Text(), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='active'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_ingredients_canonical_name', 'ingredients', ['canonical_name'], unique=True)

    op.create_table(
        'ingredient_aliases',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('ingredient_id', sa.String(36), sa.ForeignKey('ingredients.id', ondelete='CASCADE'), nullable=False),
        sa.Column('alias', sa.String(300), nullable=False),
        sa.Column('language', sa.String(10), nullable=False, server_default='en'),
        sa.Column('source', sa.String(100), nullable=True),
    )
    op.create_index('ix_ingredient_aliases_ingredient_id', 'ingredient_aliases', ['ingredient_id'])
    op.create_index('ix_ingredient_aliases_alias', 'ingredient_aliases', ['alias'])

    op.create_table(
        'product_ingredients',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('product_id', sa.String(36), sa.ForeignKey('products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('ingredient_id', sa.String(36), sa.ForeignKey('ingredients.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('raw_text', sa.Text(), nullable=True),
        sa.Column('position', sa.Integer(), nullable=True),
        sa.Column('confidence', sa.Float(), nullable=True),
    )
    op.create_index('ix_product_ingredients_product_id', 'product_ingredients', ['product_id'])
    op.create_index('ix_product_ingredients_ingredient_id', 'product_ingredients', ['ingredient_id'])

    op.create_table(
        'evidence_sources',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('title', sa.String(300), nullable=False),
        sa.Column('publisher', sa.String(200), nullable=True),
        sa.Column('source_type', sa.String(50), nullable=False),
        sa.Column('reference', sa.Text(), nullable=True),
        sa.Column('retrieved_at', sa.String(50), nullable=True),
        sa.Column('evidence_level', sa.String(20), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        'ingredient_evidence',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('ingredient_id', sa.String(36), sa.ForeignKey('ingredients.id', ondelete='CASCADE'), nullable=False),
        sa.Column('evidence_source_id', sa.String(36), sa.ForeignKey('evidence_sources.id', ondelete='CASCADE'), nullable=False),
        sa.Column('claim_type', sa.String(100), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
    )
    op.create_index('ix_ingredient_evidence_ingredient_id', 'ingredient_evidence', ['ingredient_id'])
    op.create_index('ix_ingredient_evidence_source_id', 'ingredient_evidence', ['evidence_source_id'])

    # ── Nutrition & label ─────────────────────────────────────
    op.create_table(
        'nutrition_facts',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('product_id', sa.String(36), sa.ForeignKey('products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('serving_value', sa.Float(), nullable=True),
        sa.Column('serving_unit', sa.String(20), nullable=True),
        sa.Column('energy_kcal', sa.Float(), nullable=True),
        sa.Column('total_fat_g', sa.Float(), nullable=True),
        sa.Column('saturated_fat_g', sa.Float(), nullable=True),
        sa.Column('trans_fat_g', sa.Float(), nullable=True),
        sa.Column('total_carbs_g', sa.Float(), nullable=True),
        sa.Column('sugar_g', sa.Float(), nullable=True),
        sa.Column('added_sugar_g', sa.Float(), nullable=True),
        sa.Column('dietary_fibre_g', sa.Float(), nullable=True),
        sa.Column('protein_g', sa.Float(), nullable=True),
        sa.Column('sodium_mg', sa.Float(), nullable=True),
        sa.Column('source', sa.String(50), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_nutrition_facts_product_id', 'nutrition_facts', ['product_id'])

    op.create_table(
        'label_fields',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('product_id', sa.String(36), sa.ForeignKey('products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('field_type', sa.String(50), nullable=False),
        sa.Column('raw_value', sa.Text(), nullable=True),
        sa.Column('normalized_value', sa.Text(), nullable=True),
        sa.Column('unit', sa.String(20), nullable=True),
        sa.Column('confidence', sa.Float(), nullable=True),
        sa.Column('source', sa.String(50), nullable=True),
    )
    op.create_index('ix_label_fields_product_id', 'label_fields', ['product_id'])

    op.create_table(
        'allergen_declarations',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('product_id', sa.String(36), sa.ForeignKey('products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('declared_text', sa.Text(), nullable=True),
        sa.Column('normalized_category', sa.String(100), nullable=True),
        sa.Column('source', sa.String(50), nullable=True),
    )
    op.create_index('ix_allergen_declarations_product_id', 'allergen_declarations', ['product_id'])

    op.create_table(
        'date_fields',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('product_id', sa.String(36), sa.ForeignKey('products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('field_type', sa.String(30), nullable=False),
        sa.Column('raw_text', sa.String(100), nullable=True),
        sa.Column('parsed_date', sa.String(30), nullable=True),
        sa.Column('confidence', sa.Float(), nullable=True),
    )
    op.create_index('ix_date_fields_product_id', 'date_fields', ['product_id'])

    # ── user_restrictions (after ingredients table exists) ────
    op.create_table(
        'user_restrictions',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('restriction_type', sa.String(50), nullable=False),
        sa.Column('ingredient_id', sa.String(36), sa.ForeignKey('ingredients.id', ondelete='SET NULL'), nullable=True),
        sa.Column('raw_value', sa.String(255), nullable=True),
        sa.Column('active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_user_restrictions_user_id', 'user_restrictions', ['user_id'])

    # ── Scans ─────────────────────────────────────────────────
    op.create_table(
        'scans',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('product_id', sa.String(36), sa.ForeignKey('products.id', ondelete='SET NULL'), nullable=True),
        sa.Column('input_type', sa.String(20), nullable=False),
        sa.Column('barcode', sa.String(50), nullable=True),
        sa.Column('image_ref', sa.String(500), nullable=True),
        sa.Column('ocr_confidence', sa.Float(), nullable=True),
        sa.Column('status', sa.String(30), nullable=False, server_default='pending'),
        sa.Column('raw_ocr_text', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_scans_user_id', 'scans', ['user_id'])
    op.create_index('ix_scans_product_id', 'scans', ['product_id'])

    # ── Analysis & methodology ────────────────────────────────
    op.create_table(
        'methodology_versions',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('version', sa.String(20), nullable=False),
        sa.Column('formula_config', sa.Text(), nullable=True),
        sa.Column('effective_from', sa.String(50), nullable=True),
        sa.Column('effective_to', sa.String(50), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='active'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_methodology_versions_version', 'methodology_versions', ['version'], unique=True)

    op.create_table(
        'model_versions',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('model_type', sa.String(50), nullable=False),
        sa.Column('version', sa.String(50), nullable=False),
        sa.Column('provider', sa.String(100), nullable=True),
        sa.Column('config', sa.Text(), nullable=True),
        sa.Column('evaluation_metrics', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        'analysis_results',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('scan_id', sa.String(36), sa.ForeignKey('scans.id', ondelete='CASCADE'), nullable=False),
        sa.Column('methodology_version_id', sa.String(36), sa.ForeignKey('methodology_versions.id', ondelete='SET NULL'), nullable=True),
        sa.Column('ingredient_score', sa.Float(), nullable=True),
        sa.Column('nutrition_score', sa.Float(), nullable=True),
        sa.Column('suitability_score', sa.Float(), nullable=True),
        sa.Column('overall_score', sa.Float(), nullable=True),
        sa.Column('action_label', sa.String(50), nullable=True),
        sa.Column('confidence', sa.Float(), nullable=True),
        sa.Column('explanation', sa.Text(), nullable=True),
        sa.Column('provenance', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_analysis_results_scan_id', 'analysis_results', ['scan_id'])

    op.create_table(
        'analysis_reasons',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('analysis_result_id', sa.String(36), sa.ForeignKey('analysis_results.id', ondelete='CASCADE'), nullable=False),
        sa.Column('reason_code', sa.String(100), nullable=False),
        sa.Column('weight', sa.Float(), nullable=True),
        sa.Column('explanation', sa.Text(), nullable=True),
    )
    op.create_index('ix_analysis_reasons_result_id', 'analysis_reasons', ['analysis_result_id'])

    op.create_table(
        'recommendations',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source_product_id', sa.String(36), sa.ForeignKey('products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('candidate_product_id', sa.String(36), sa.ForeignKey('products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('rank', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('score', sa.Float(), nullable=True),
        sa.Column('reasons', sa.Text(), nullable=True),
        sa.Column('methodology_version_id', sa.String(36), sa.ForeignKey('methodology_versions.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_recommendations_user_id', 'recommendations', ['user_id'])
    op.create_index('ix_recommendations_source_product_id', 'recommendations', ['source_product_id'])

    op.create_table(
        'comparisons',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('product_a_id', sa.String(36), sa.ForeignKey('products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('product_b_id', sa.String(36), sa.ForeignKey('products.id', ondelete='CASCADE'), nullable=False),
        sa.Column('summary', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_comparisons_user_id', 'comparisons', ['user_id'])

    op.create_table(
        'audit_logs',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('actor', sa.String(36), nullable=True),
        sa.Column('entity_type', sa.String(50), nullable=False),
        sa.Column('entity_id', sa.String(36), nullable=True),
        sa.Column('action', sa.String(50), nullable=False),
        sa.Column('before_ref', sa.Text(), nullable=True),
        sa.Column('after_ref', sa.Text(), nullable=True),
        sa.Column('timestamp', sa.String(50), nullable=False),
    )
    op.create_index('ix_audit_logs_entity', 'audit_logs', ['entity_type', 'entity_id'])


def downgrade() -> None:
    op.drop_table('audit_logs')
    op.drop_table('comparisons')
    op.drop_table('recommendations')
    op.drop_table('analysis_reasons')
    op.drop_table('analysis_results')
    op.drop_table('model_versions')
    op.drop_table('methodology_versions')
    op.drop_table('scans')
    op.drop_table('user_restrictions')
    op.drop_table('date_fields')
    op.drop_table('allergen_declarations')
    op.drop_table('label_fields')
    op.drop_table('nutrition_facts')
    op.drop_table('ingredient_evidence')
    op.drop_table('evidence_sources')
    op.drop_table('product_ingredients')
    op.drop_table('ingredient_aliases')
    op.drop_table('ingredients')
    op.drop_table('product_sources')
    op.drop_table('product_aliases')
    op.drop_table('products')
    op.drop_table('product_categories')
    op.drop_table('consents')
    op.drop_table('user_goals')
    op.drop_table('user_preferences')
    op.drop_table('users')
