"""Add missing tenant_configurations table

Revision ID: 005
Revises: 004
Create Date: 2024-01-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '005'
down_revision = '004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create tenant_configurations table if it doesn't exist
    op.execute("""
        CREATE TABLE IF NOT EXISTS tenant_configurations (
            id SERIAL PRIMARY KEY,
            tenant_id INTEGER NOT NULL,
            store_logo_url VARCHAR(500),
            store_banner_url VARCHAR(500),
            store_theme VARCHAR(50) DEFAULT 'default',
            store_favicon_url VARCHAR(500),
            business_hours JSONB DEFAULT '{}',
            delivery_zones JSONB DEFAULT '[]',
            pickup_locations JSONB DEFAULT '[]',
            delivery_fees JSONB DEFAULT '{}',
            accepted_payment_methods JSONB DEFAULT '[]',
            payment_terms TEXT,
            notification_preferences JSONB DEFAULT '{}',
            sms_provider_config JSONB DEFAULT '{}',
            whatsapp_config JSONB DEFAULT '{}',
            kra_integration_enabled BOOLEAN DEFAULT true,
            vat_rate VARCHAR(10) DEFAULT '16.0',
            tax_exempt_categories JSONB DEFAULT '[]',
            password_policy JSONB DEFAULT '{}',
            session_timeout INTEGER DEFAULT 3600,
            mfa_required BOOLEAN DEFAULT false,
            analytics_enabled BOOLEAN DEFAULT true,
            tracking_code TEXT,
            conversion_goals JSONB DEFAULT '[]',
            custom_fields JSONB DEFAULT '{}',
            created_at TIMESTAMPTZ DEFAULT now(),
            updated_at TIMESTAMPTZ DEFAULT now()
        )
    """)
    
    # Create index for tenant_configurations
    op.execute("CREATE INDEX IF NOT EXISTS idx_tenant_configurations_tenant_id ON tenant_configurations (tenant_id)")
    
    # Create foreign key constraint if it doesn't exist
    op.execute("""
        DO $$ 
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.table_constraints 
                WHERE constraint_name = 'fk_tenant_configurations_tenant_id'
            ) THEN
                ALTER TABLE tenant_configurations 
                ADD CONSTRAINT fk_tenant_configurations_tenant_id 
                FOREIGN KEY (tenant_id) REFERENCES tenants(id);
            END IF;
        END $$;
    """)


def downgrade() -> None:
    # Drop foreign key constraint
    op.execute("""
        DO $$ 
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.table_constraints 
                WHERE constraint_name = 'fk_tenant_configurations_tenant_id'
            ) THEN
                ALTER TABLE tenant_configurations 
                DROP CONSTRAINT fk_tenant_configurations_tenant_id;
            END IF;
        END $$;
    """)
    
    # Drop index
    op.execute("DROP INDEX IF EXISTS idx_tenant_configurations_tenant_id")
    
    # Drop table
    op.execute("DROP TABLE IF EXISTS tenant_configurations")
