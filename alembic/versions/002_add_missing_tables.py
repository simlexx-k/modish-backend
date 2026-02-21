"""Add missing tables

Revision ID: 002
Revises: 001
Create Date: 2024-01-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create tax-related enum types
    op.execute("CREATE TYPE tax_type AS ENUM ('vat', 'excise', 'import', 'export')")
    op.execute("CREATE TYPE tax_status AS ENUM ('pending', 'calculated', 'paid', 'overdue', 'exempt')")
    
    # Create tax_rates table
    op.create_table('tax_rates',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('tax_type', sa.Enum('vat', 'excise', 'import', 'export', name='tax_type'), nullable=False),
        sa.Column('rate_percentage', sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column('effective_from', sa.DateTime(timezone=True), nullable=False),
        sa.Column('effective_to', sa.DateTime(timezone=True)),
        sa.Column('description', sa.Text()),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create tax_calculations table
    op.create_table('tax_calculations',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('order_id', sa.BigInteger(), nullable=False),
        sa.Column('tax_type', sa.Enum('vat', 'excise', 'import', 'export', name='tax_type'), nullable=False),
        sa.Column('taxable_amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('tax_amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('tax_rate_id', sa.BigInteger(), nullable=False),
        sa.Column('status', sa.Enum('pending', 'calculated', 'paid', 'overdue', 'exempt', name='tax_status'), default='pending'),
        sa.Column('calculated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('paid_at', sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create exchange_rates table
    op.create_table('exchange_rates',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('from_currency', sa.CHAR(length=3), nullable=False),
        sa.Column('to_currency', sa.CHAR(length=3), nullable=False),
        sa.Column('rate', sa.Numeric(precision=10, scale=6), nullable=False),
        sa.Column('source', sa.Text(), nullable=False),
        sa.Column('valid_from', sa.DateTime(timezone=True), nullable=False),
        sa.Column('valid_to', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes
    op.create_index('idx_tax_rates_type', 'tax_rates', ['tax_type'])
    op.create_index('idx_tax_calculations_order', 'tax_calculations', ['order_id'])
    op.create_index('idx_exchange_rates_currencies', 'exchange_rates', ['from_currency', 'to_currency'])


def downgrade() -> None:
    # Drop indexes
    op.drop_index('idx_exchange_rates_currencies', table_name='exchange_rates')
    op.drop_index('idx_tax_calculations_order', table_name='tax_calculations')
    op.drop_index('idx_tax_rates_type', table_name='tax_rates')
    
    # Drop tables
    op.drop_table('exchange_rates')
    op.drop_table('tax_calculations')
    op.drop_table('tax_rates')
    
    # Drop enum types
    op.execute("DROP TYPE tax_status")
    op.execute("DROP TYPE tax_type")
