"""
create inventorystatus enum and align products.inventory_status to enum

Revision ID: 008
Revises: 007
Create Date: 2025-09-18
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '008'
down_revision = '007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create enum type if not exists with labels matching SQLAlchemy Enum names
    op.execute(
        """
        DO $$ BEGIN
            CREATE TYPE inventorystatus AS ENUM ('IN_STOCK','LOW_STOCK','OUT_OF_STOCK','DISCONTINUED');
        EXCEPTION
            WHEN duplicate_object THEN NULL;
        END $$;
        """
    )

    # Drop old default (text) to allow type change
    op.execute("ALTER TABLE products ALTER COLUMN inventory_status DROP DEFAULT")

    # Ensure column exists first (added in 007), then cast to enum and set default
    op.execute(
        """
        ALTER TABLE products
        ALTER COLUMN inventory_status TYPE inventorystatus
        USING (
            CASE
                WHEN inventory_status IS NULL THEN 'OUT_OF_STOCK'
                WHEN inventory_status IN ('IN_STOCK','LOW_STOCK','OUT_OF_STOCK','DISCONTINUED') THEN inventory_status
                ELSE UPPER(inventory_status)
            END::inventorystatus
        )
        """
    )
    op.execute("ALTER TABLE products ALTER COLUMN inventory_status SET DEFAULT 'OUT_OF_STOCK'::inventorystatus")


def downgrade() -> None:
    # Convert back to VARCHAR, then drop enum type
    op.execute("ALTER TABLE products ALTER COLUMN inventory_status TYPE VARCHAR(20)")
    op.execute("DROP TYPE IF EXISTS inventorystatus")
