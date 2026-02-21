"""
rename media enums to uppercase to match SQLAlchemy Enum names

Revision ID: 010
Revises: 009
Create Date: 2025-09-18
"""

from alembic import op


# revision identifiers, used by Alembic.
revision = '010'
down_revision = '009'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Rename mediatype values
    op.execute("ALTER TYPE mediatype RENAME VALUE 'image' TO 'IMAGE'")
    op.execute("ALTER TYPE mediatype RENAME VALUE 'video' TO 'VIDEO'")
    op.execute("ALTER TYPE mediatype RENAME VALUE 'document' TO 'DOCUMENT'")
    op.execute("ALTER TYPE mediatype RENAME VALUE 'audio' TO 'AUDIO'")

    # Rename imageformat values
    op.execute("ALTER TYPE imageformat RENAME VALUE 'jpeg' TO 'JPEG'")
    op.execute("ALTER TYPE imageformat RENAME VALUE 'png' TO 'PNG'")
    op.execute("ALTER TYPE imageformat RENAME VALUE 'webp' TO 'WEBP'")
    op.execute("ALTER TYPE imageformat RENAME VALUE 'gif' TO 'GIF'")
    op.execute("ALTER TYPE imageformat RENAME VALUE 'avif' TO 'AVIF'")

    # Rename mediastatus values
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'uploading' TO 'UPLOADING'")
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'processing' TO 'PROCESSING'")
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'active' TO 'ACTIVE'")
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'inactive' TO 'INACTIVE'")
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'failed' TO 'FAILED'")
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'deleted' TO 'DELETED'")

    # Fix defaults on product_media to uppercase
    op.execute("ALTER TABLE product_media ALTER COLUMN media_type SET DEFAULT 'IMAGE'::mediatype")
    op.execute("ALTER TABLE product_media ALTER COLUMN status SET DEFAULT 'UPLOADING'::mediastatus")


def downgrade() -> None:
    # Reverse defaults
    op.execute("ALTER TABLE product_media ALTER COLUMN status SET DEFAULT 'uploading'::mediastatus")
    op.execute("ALTER TABLE product_media ALTER COLUMN media_type SET DEFAULT 'image'::mediatype")

    # Rename mediastatus values back
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'DELETED' TO 'deleted'")
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'FAILED' TO 'failed'")
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'INACTIVE' TO 'inactive'")
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'ACTIVE' TO 'active'")
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'PROCESSING' TO 'processing'")
    op.execute("ALTER TYPE mediastatus RENAME VALUE 'UPLOADING' TO 'uploading'")

    # Rename imageformat values back
    op.execute("ALTER TYPE imageformat RENAME VALUE 'AVIF' TO 'avif'")
    op.execute("ALTER TYPE imageformat RENAME VALUE 'GIF' TO 'gif'")
    op.execute("ALTER TYPE imageformat RENAME VALUE 'WEBP' TO 'webp'")
    op.execute("ALTER TYPE imageformat RENAME VALUE 'PNG' TO 'png'")
    op.execute("ALTER TYPE imageformat RENAME VALUE 'JPEG' TO 'jpeg'")

    # Rename mediatype values back
    op.execute("ALTER TYPE mediatype RENAME VALUE 'AUDIO' TO 'audio'")
    op.execute("ALTER TYPE mediatype RENAME VALUE 'DOCUMENT' TO 'document'")
    op.execute("ALTER TYPE mediatype RENAME VALUE 'VIDEO' TO 'video'")
    op.execute("ALTER TYPE mediatype RENAME VALUE 'IMAGE' TO 'image'")

