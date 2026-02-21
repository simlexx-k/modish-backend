"""Create multi-tenancy tables

Revision ID: 004
Revises: 003
Create Date: 2024-01-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '004'
down_revision = '003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create enum types
    op.execute("CREATE TYPE tenantstatus AS ENUM ('active', 'suspended', 'inactive', 'maintenance', 'pending_activation')")
    op.execute("CREATE TYPE tenantplan AS ENUM ('basic', 'professional', 'enterprise', 'custom')")
    
    # Create tenants table
    op.create_table('tenants',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('tenant_id', sa.String(length=50), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('slug', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('contact_email', sa.String(length=255), nullable=False),
        sa.Column('contact_phone', sa.String(length=20), nullable=True),
        sa.Column('website_url', sa.String(length=255), nullable=True),
        sa.Column('business_name', sa.String(length=255), nullable=False),
        sa.Column('business_registration_number', sa.String(length=100), nullable=True),
        sa.Column('tax_pin', sa.String(length=20), nullable=True),
        sa.Column('vat_number', sa.String(length=20), nullable=True),
        sa.Column('country', sa.String(length=3), nullable=False, server_default='KE'),
        sa.Column('county', sa.String(length=100), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=True),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('postal_code', sa.String(length=20), nullable=True),
        sa.Column('default_currency', sa.String(length=3), nullable=False, server_default='KES'),
        sa.Column('default_language', sa.String(length=2), nullable=False, server_default='EN'),
        sa.Column('timezone', sa.String(length=50), nullable=False, server_default='Africa/Nairobi'),
        sa.Column('plan', sa.Enum('basic', 'professional', 'enterprise', 'custom', name='tenantplan'), nullable=False, server_default='basic'),
        sa.Column('subscription_start_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('subscription_end_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('billing_cycle', sa.String(length=20), nullable=True, server_default='monthly'),
        sa.Column('status', sa.Enum('active', 'suspended', 'inactive', 'maintenance', 'pending_activation', name='tenantstatus'), nullable=False, server_default='pending_activation'),
        sa.Column('max_users', sa.Integer(), nullable=True, server_default='5'),
        sa.Column('max_products', sa.Integer(), nullable=True, server_default='1000'),
        sa.Column('max_orders_per_month', sa.Integer(), nullable=True, server_default='1000'),
        sa.Column('features_enabled', sa.JSON(), nullable=True, server_default='{}'),
        sa.Column('custom_settings', sa.JSON(), nullable=True, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('activated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('suspended_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create tenant_configurations table
    op.create_table('tenant_configurations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('tenant_id', sa.Integer(), nullable=False),
        sa.Column('store_logo_url', sa.String(length=500), nullable=True),
        sa.Column('store_banner_url', sa.String(length=500), nullable=True),
        sa.Column('store_theme', sa.String(length=50), nullable=True, server_default='default'),
        sa.Column('store_favicon_url', sa.String(length=500), nullable=True),
        sa.Column('business_hours', sa.JSON(), nullable=True, server_default='{}'),
        sa.Column('delivery_zones', sa.JSON(), nullable=True, server_default='[]'),
        sa.Column('pickup_locations', sa.JSON(), nullable=True, server_default='[]'),
        sa.Column('delivery_fees', sa.JSON(), nullable=True, server_default='{}'),
        sa.Column('accepted_payment_methods', sa.JSON(), nullable=True, server_default='[]'),
        sa.Column('payment_terms', sa.Text(), nullable=True),
        sa.Column('notification_preferences', sa.JSON(), nullable=True, server_default='{}'),
        sa.Column('sms_provider_config', sa.JSON(), nullable=True, server_default='{}'),
        sa.Column('whatsapp_config', sa.JSON(), nullable=True, server_default='{}'),
        sa.Column('kra_integration_enabled', sa.Boolean(), nullable=True, server_default='true'),
        sa.Column('vat_rate', sa.String(length=10), nullable=True, server_default='16.0'),
        sa.Column('tax_exempt_categories', sa.JSON(), nullable=True, server_default='[]'),
        sa.Column('password_policy', sa.JSON(), nullable=True, server_default='{}'),
        sa.Column('session_timeout', sa.Integer(), nullable=True, server_default='3600'),
        sa.Column('mfa_required', sa.Boolean(), nullable=True, server_default='false'),
        sa.Column('analytics_enabled', sa.Boolean(), nullable=True, server_default='true'),
        sa.Column('tracking_code', sa.Text(), nullable=True),
        sa.Column('conversion_goals', sa.JSON(), nullable=True, server_default='[]'),
        sa.Column('custom_fields', sa.JSON(), nullable=True, server_default='{}'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create tenant_users table
    op.create_table('tenant_users',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('tenant_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('role', sa.String(length=50), nullable=False, server_default='customer'),
        sa.Column('permissions', sa.JSON(), nullable=True, server_default='[]'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_verified', sa.Boolean(), nullable=True, server_default='false'),
        sa.Column('can_access_admin', sa.Boolean(), nullable=True, server_default='false'),
        sa.Column('can_manage_products', sa.Boolean(), nullable=True, server_default='false'),
        sa.Column('can_manage_orders', sa.Boolean(), nullable=True, server_default='false'),
        sa.Column('can_manage_users', sa.Boolean(), nullable=True, server_default='false'),
        sa.Column('can_view_analytics', sa.Boolean(), nullable=True, server_default='false'),
        sa.Column('joined_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('last_access_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes for better performance
    op.create_index('idx_tenants_tenant_id', 'tenants', ['tenant_id'], unique=True)
    op.create_index('idx_tenants_slug', 'tenants', ['slug'], unique=True)
    op.create_index('idx_tenants_status', 'tenants', ['status'])
    op.create_index('idx_tenants_plan', 'tenants', ['plan'])
    op.create_index('idx_tenants_country', 'tenants', ['country'])
    op.create_index('idx_tenants_county', 'tenants', ['county'])
    
    op.create_index('idx_tenant_configurations_tenant_id', 'tenant_configurations', ['tenant_id'])
    
    op.create_index('idx_tenant_users_tenant_id', 'tenant_users', ['tenant_id'])
    op.create_index('idx_tenant_users_user_id', 'tenant_users', ['user_id'])
    op.create_index('idx_tenant_users_role', 'tenant_users', ['role'])
    op.create_index('idx_tenant_users_active', 'tenant_users', ['is_active'])
    
    # Create foreign key constraints
    op.create_foreign_key('fk_tenant_configurations_tenant_id', 'tenant_configurations', 'tenants', ['tenant_id'], ['id'])
    op.create_foreign_key('fk_tenant_users_tenant_id', 'tenant_users', 'tenants', ['tenant_id'], ['id'])
    op.create_foreign_key('fk_tenant_users_user_id', 'tenant_users', 'users', ['user_id'], ['id'])


def downgrade() -> None:
    # Drop foreign key constraints
    op.drop_constraint('fk_tenant_users_user_id', 'tenant_users', type_='foreignkey')
    op.drop_constraint('fk_tenant_users_tenant_id', 'tenant_users', type_='foreignkey')
    op.drop_constraint('fk_tenant_configurations_tenant_id', 'tenant_configurations', type_='foreignkey')
    
    # Drop indexes
    op.drop_index('idx_tenant_users_active', table_name='tenant_users')
    op.drop_index('idx_tenant_users_role', table_name='tenant_users')
    op.drop_index('idx_tenant_users_user_id', table_name='tenant_users')
    op.drop_index('idx_tenant_users_tenant_id', table_name='tenant_users')
    
    op.drop_index('idx_tenant_configurations_tenant_id', table_name='tenant_configurations')
    
    op.drop_index('idx_tenants_county', table_name='tenants')
    op.drop_index('idx_tenants_country', table_name='tenants')
    op.drop_index('idx_tenants_plan', table_name='tenants')
    op.drop_index('idx_tenants_status', table_name='tenants')
    op.drop_index('idx_tenants_slug', table_name='tenants')
    op.drop_index('idx_tenants_tenant_id', table_name='tenants')
    
    # Drop tables
    op.drop_table('tenant_users')
    op.drop_table('tenant_configurations')
    op.drop_table('tenants')
    
    # Drop enum types
    op.execute("DROP TYPE tenantplan")
    op.execute("DROP TYPE tenantstatus")
