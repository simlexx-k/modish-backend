"""
add theme fields to user_preferences

Revision ID: 006
Revises: 005
Create Date: 2025-09-18
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '006'
down_revision = '005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('user_preferences', sa.Column('theme_mode', sa.String(length=10), nullable=True))
    op.add_column('user_preferences', sa.Column('primary_palette', sa.String(length=30), nullable=True))
    # Set defaults for existing rows
    op.execute("UPDATE user_preferences SET theme_mode='system' WHERE theme_mode IS NULL")
    op.execute("UPDATE user_preferences SET primary_palette='default' WHERE primary_palette IS NULL")


def downgrade() -> None:
    op.drop_column('user_preferences', 'primary_palette')
    op.drop_column('user_preferences', 'theme_mode')
