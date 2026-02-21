"""
add missing product columns to align with models

Revision ID: 007
Revises: 006
Create Date: 2025-09-18
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '007'
down_revision = '006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add columns to products if they don't exist
    op.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS is_featured BOOLEAN DEFAULT FALSE")
    op.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS stock_quantity INTEGER DEFAULT 0")
    op.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS reserved_quantity INTEGER DEFAULT 0")
    op.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS low_stock_threshold INTEGER DEFAULT 10")
    op.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS max_stock_level INTEGER DEFAULT 1000")
    op.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS inventory_status VARCHAR(20) DEFAULT 'out_of_stock'")
    op.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS allow_backorders BOOLEAN DEFAULT FALSE")
    op.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS backorder_quantity INTEGER DEFAULT 0")


def downgrade() -> None:
    # Optionally drop columns (safe even if not present)
    op.execute("ALTER TABLE products DROP COLUMN IF EXISTS backorder_quantity")
    op.execute("ALTER TABLE products DROP COLUMN IF EXISTS allow_backorders")
    op.execute("ALTER TABLE products DROP COLUMN IF EXISTS inventory_status")
    op.execute("ALTER TABLE products DROP COLUMN IF EXISTS max_stock_level")
    op.execute("ALTER TABLE products DROP COLUMN IF EXISTS low_stock_threshold")
    op.execute("ALTER TABLE products DROP COLUMN IF EXISTS reserved_quantity")
    op.execute("ALTER TABLE products DROP COLUMN IF EXISTS stock_quantity")
    op.execute("ALTER TABLE products DROP COLUMN IF EXISTS is_featured")

