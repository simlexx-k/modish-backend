"""
create product_media table and supporting enums

Revision ID: 009
Revises: 008
Create Date: 2025-09-18
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '009'
down_revision = '008'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create enum types if not exist
    op.execute(
        """
        DO $$ BEGIN
            CREATE TYPE mediatype AS ENUM ('image','video','document','audio');
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        """
    )
    op.execute(
        """
        DO $$ BEGIN
            CREATE TYPE imageformat AS ENUM ('jpeg','png','webp','gif','avif');
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        """
    )
    op.execute(
        """
        DO $$ BEGIN
            CREATE TYPE mediastatus AS ENUM ('uploading','processing','active','inactive','failed','deleted');
        EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        """
    )

    # Create product_media table if not exists
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS product_media (
            id SERIAL PRIMARY KEY,
            product_id INTEGER NOT NULL REFERENCES products(id),
            variant_id INTEGER,
            media_type mediatype DEFAULT 'image',
            original_filename VARCHAR(255) NOT NULL,
            stored_filename VARCHAR(255) NOT NULL UNIQUE,
            file_extension VARCHAR(10) NOT NULL,
            mime_type VARCHAR(100) NOT NULL,
            file_size INTEGER NOT NULL,
            dimensions JSONB,
            duration INTEGER,
            image_format imageformat,
            is_primary BOOLEAN DEFAULT FALSE,
            alt_text VARCHAR(255),
            caption TEXT,
            status mediastatus DEFAULT 'uploading',
            processing_metadata JSONB,
            optimization_level VARCHAR(50) DEFAULT 'standard',
            storage_path VARCHAR(500) NOT NULL,
            storage_provider VARCHAR(50) DEFAULT 'local',
            bucket_name VARCHAR(100),
            region VARCHAR(50),
            has_thumbnails BOOLEAN DEFAULT FALSE,
            thumbnail_paths JSONB,
            tags JSONB,
            media_metadata JSONB,
            is_active BOOLEAN DEFAULT TRUE,
            sort_order INTEGER DEFAULT 0,
            views_count INTEGER DEFAULT 0,
            created_at TIMESTAMPTZ DEFAULT now(),
            updated_at TIMESTAMPTZ DEFAULT now()
        )
        """
    )

    # Indexes
    op.execute("CREATE INDEX IF NOT EXISTS idx_product_media_product ON product_media (product_id)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_product_media_status ON product_media (status)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_product_media_type ON product_media (media_type)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_product_media_primary ON product_media (is_primary)")
    op.execute("CREATE INDEX IF NOT EXISTS idx_product_media_stored_filename ON product_media (stored_filename)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS product_media")
    op.execute("DROP TYPE IF EXISTS mediastatus")
    op.execute("DROP TYPE IF EXISTS imageformat")
    op.execute("DROP TYPE IF EXISTS mediatype")

