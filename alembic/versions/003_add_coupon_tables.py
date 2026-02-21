"""Add coupon tables

Revision ID: 003
Revises: 002
Create Date: 2024-01-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '003'
down_revision = '002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create coupon-related enum types
    op.execute("CREATE TYPE discount_type AS ENUM ('percentage', 'fixed_amount', 'free_shipping', 'buy_x_get_y')")
    op.execute("CREATE TYPE coupon_status AS ENUM ('active', 'inactive', 'expired', 'depleted')")
    
    # Create coupons table
    op.create_table('coupons',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('discount_type', sa.Enum('percentage', 'fixed_amount', 'free_shipping', 'buy_x_get_y', name='discount_type'), nullable=False),
        sa.Column('discount_value', sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column('minimum_order_amount', sa.Numeric(precision=12, scale=2), default=0),
        sa.Column('maximum_discount_amount', sa.Numeric(precision=12, scale=2)),
        sa.Column('max_usage_count', sa.Integer()),
        sa.Column('max_usage_per_user', sa.Integer(), default=1),
        sa.Column('current_usage_count', sa.Integer(), default=0),
        sa.Column('valid_from', sa.DateTime(timezone=True), nullable=False),
        sa.Column('valid_until', sa.DateTime(timezone=True)),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('applicable_products', sa.Text()),
        sa.Column('applicable_categories', sa.Text()),
        sa.Column('applicable_user_types', sa.Text()),
        sa.Column('first_time_user_only', sa.Boolean(), default=False),
        sa.Column('created_by', sa.BigInteger(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create coupon_usages table
    op.create_table('coupon_usages',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('coupon_id', sa.BigInteger(), nullable=False),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('order_id', sa.BigInteger(), nullable=False),
        sa.Column('discount_amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('order_amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('order_amount_after_discount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('used_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('ip_address', sa.String(length=45)),
        sa.Column('user_agent', sa.Text()),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create discount_rules table
    op.create_table('discount_rules',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('rule_type', sa.String(length=100), nullable=False),
        sa.Column('conditions', sa.Text(), nullable=False),
        sa.Column('discount_config', sa.Text(), nullable=False),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('priority', sa.Integer(), default=0),
        sa.Column('valid_from', sa.DateTime(timezone=True)),
        sa.Column('valid_until', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes
    op.create_index('idx_coupons_code', 'coupons', ['code'])
    op.create_index('idx_coupons_status', 'coupons', ['is_active'])
    op.create_index('idx_coupon_usages_coupon', 'coupon_usages', ['coupon_id'])
    op.create_index('idx_coupon_usages_user', 'coupon_usages', ['user_id'])
    op.create_index('idx_discount_rules_type', 'discount_rules', ['rule_type'])
    op.create_index('idx_discount_rules_active', 'discount_rules', ['is_active'])


def downgrade() -> None:
    # Drop indexes
    op.drop_index('idx_discount_rules_active', table_name='discount_rules')
    op.drop_index('idx_discount_rules_type', table_name='discount_rules')
    op.drop_index('idx_coupon_usages_user', table_name='coupon_usages')
    op.drop_index('idx_coupon_usages_coupon', table_name='coupon_usages')
    op.drop_index('idx_coupons_status', table_name='coupons')
    op.drop_index('idx_coupons_code', table_name='coupons')
    
    # Drop tables
    op.drop_table('discount_rules')
    op.drop_table('coupon_usages')
    op.drop_table('coupons')
    
    # Drop enum types
    op.execute("DROP TYPE coupon_status")
    op.execute("DROP TYPE discount_type")
