"""Initial schema

Revision ID: 001
Revises: 
Create Date: 2024-01-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create enum types (idempotent)
    op.execute("""
    DO $$ BEGIN
        CREATE TYPE user_role AS ENUM ('customer', 'admin', 'manager', 'support');
    EXCEPTION
        WHEN duplicate_object THEN NULL;
    END $$;
    """)
    op.execute("""
    DO $$ BEGIN
        CREATE TYPE order_status AS ENUM ('draft', 'pending_payment', 'paid', 'fulfilling', 'fulfilled', 'cancelled', 'refunded');
    EXCEPTION
        WHEN duplicate_object THEN NULL;
    END $$;
    """)
    op.execute("""
    DO $$ BEGIN
        CREATE TYPE payment_status AS ENUM ('pending', 'processing', 'completed', 'failed', 'cancelled', 'refunded');
    EXCEPTION
        WHEN duplicate_object THEN NULL;
    END $$;
    """)
    op.execute("""
    DO $$ BEGIN
        CREATE TYPE payment_provider AS ENUM ('mpesa', 'stripe', 'airtel_money', 'equitel', 'cash');
    EXCEPTION
        WHEN duplicate_object THEN NULL;
    END $$;
    """)
    op.execute("""
    DO $$ BEGIN
        CREATE TYPE delivery_method AS ENUM ('local_pickup', 'courier', 'self_delivery');
    EXCEPTION
        WHEN duplicate_object THEN NULL;
    END $$;
    """)
    
    # Create currencies table
    op.create_table('currencies',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('code', sa.CHAR(length=3), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('symbol', sa.Text(), nullable=False),
        sa.Column('exchange_rate', sa.Numeric(precision=10, scale=6), nullable=False),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('is_default', sa.Boolean(), default=False),
        sa.Column('last_updated', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create users table
    op.create_table('users',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('hashed_password', sa.String(length=255), nullable=False),
        sa.Column('role', sa.Enum('customer', 'admin', 'manager', 'support', name='user_role'), default='customer'),
        sa.Column('phone', sa.String(length=20)),
        sa.Column('first_name', sa.String(length=100)),
        sa.Column('last_name', sa.String(length=100)),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('is_verified', sa.Boolean(), default=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create categories table
    op.create_table('categories',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('slug', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('parent_id', sa.BigInteger()),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('sort_order', sa.Integer(), default=0),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create products table
    op.create_table('products',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('sku', sa.String(length=100), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('slug', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('price', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('currency', sa.String(length=3), default='KES'),
        sa.Column('status', sa.String(length=50), default='active'),
        sa.Column('category_id', sa.BigInteger()),
        sa.Column('brand', sa.String(length=100)),
        sa.Column('is_active', sa.Boolean(), default=True),
        sa.Column('stock_quantity', sa.Integer(), default=0),
        sa.Column('reserved_quantity', sa.Integer(), default=0),
        sa.Column('low_stock_threshold', sa.Integer(), default=10),
        sa.Column('max_stock_level', sa.Integer(), default=1000),
        sa.Column('allow_backorders', sa.Boolean(), default=False),
        sa.Column('backorder_quantity', sa.Integer(), default=0),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create orders table
    op.create_table('orders',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('order_number', sa.String(length=50), nullable=False),
        sa.Column('status', sa.Enum('draft', 'pending_payment', 'paid', 'fulfilling', 'fulfilled', 'cancelled', 'refunded', name='order_status'), default='draft'),
        sa.Column('total_amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('currency', sa.String(length=3), default='KES'),
        sa.Column('exchange_rate_applied', sa.Numeric(precision=10, scale=6), default=1.0),
        sa.Column('delivery_method', sa.Enum('local_pickup', 'courier', 'self_delivery', name='delivery_method')),
        sa.Column('notes', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create order_items table
    op.create_table('order_items',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('order_id', sa.BigInteger(), nullable=False),
        sa.Column('product_id', sa.BigInteger(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('unit_price', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('currency_at_time', sa.String(length=3), default='KES'),
        sa.Column('total_price', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create payments table
    op.create_table('payments',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('order_id', sa.BigInteger(), nullable=False),
        sa.Column('amount', sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column('currency', sa.String(length=3), default='KES'),
        sa.Column('exchange_rate', sa.Numeric(precision=10, scale=6), default=1.0),
        sa.Column('provider', sa.Enum('mpesa', 'stripe', 'airtel_money', 'equitel', 'cash', name='payment_provider'), nullable=False),
        sa.Column('status', sa.Enum('pending', 'processing', 'completed', 'failed', 'cancelled', 'refunded', name='payment_status'), default='pending'),
        sa.Column('transaction_id', sa.String(length=255)),
        sa.Column('mpesa_transaction_id', sa.String(length=255)),
        sa.Column('phone_number', sa.String(length=20)),
        sa.Column('reference', sa.String(length=255)),
        sa.Column('description', sa.Text()),
        sa.Column('payment_metadata', sa.Text()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create reviews table
    op.create_table('reviews',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('product_id', sa.BigInteger(), nullable=False),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('order_id', sa.BigInteger()),
        sa.Column('rating', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=255)),
        sa.Column('comment', sa.Text()),
        sa.Column('status', sa.String(length=20), default='pending'),
        sa.Column('moderated_by', sa.BigInteger()),
        sa.Column('moderation_notes', sa.Text()),
        sa.Column('is_verified_purchase', sa.Boolean(), default=False),
        sa.Column('helpful_votes', sa.Integer(), default=0),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('moderated_at', sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create wishlists table
    op.create_table('wishlists',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text()),
        sa.Column('is_public', sa.Boolean(), default=False),
        sa.Column('is_default', sa.Boolean(), default=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create wishlist_items table
    op.create_table('wishlist_items',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('wishlist_id', sa.BigInteger(), nullable=False),
        sa.Column('product_id', sa.BigInteger(), nullable=False),
        sa.Column('added_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('notes', sa.Text()),
        sa.Column('priority', sa.String(length=20), default='medium'),
        sa.Column('is_available', sa.Boolean(), default=True),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create user_preferences table
    op.create_table('user_preferences',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('preferred_currency', sa.CHAR(length=3), default='KES'),
        sa.Column('preferred_language', sa.CHAR(length=2), default='EN'),
        sa.Column('display_format', sa.Text(), default='standard'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create addresses table
    op.create_table('addresses',
        sa.Column('id', sa.BigInteger(), nullable=False),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('line1', sa.String(length=255), nullable=False),
        sa.Column('line2', sa.String(length=255)),
        sa.Column('city', sa.String(length=100), nullable=False),
        sa.Column('county', sa.String(length=100), nullable=False),
        sa.Column('postal_code', sa.String(length=20)),
        sa.Column('country', sa.String(length=100), default='Kenya'),
        sa.Column('is_default', sa.Boolean(), default=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.PrimaryKeyConstraint('id')
    )
    
    # Create indexes
    op.create_index('idx_users_email', 'users', ['email'])
    op.create_index('idx_products_sku', 'products', ['sku'])
    op.create_index('idx_products_category', 'products', ['category_id'])
    op.create_index('idx_orders_user', 'orders', ['user_id'])
    op.create_index('idx_orders_status', 'orders', ['status'])
    op.create_index('idx_order_items_order', 'order_items', ['order_id'])
    op.create_index('idx_payments_order', 'payments', ['order_id'])
    op.create_index('idx_reviews_product', 'reviews', ['product_id'])
    op.create_index('idx_wishlists_user', 'wishlists', ['user_id'])
    op.create_index('idx_wishlist_items_wishlist', 'wishlist_items', ['wishlist_id'])


def downgrade() -> None:
    # Drop indexes
    op.drop_index('idx_wishlist_items_wishlist', table_name='wishlist_items')
    op.drop_index('idx_wishlists_user', table_name='wishlists')
    op.drop_index('idx_reviews_product', table_name='reviews')
    op.drop_index('idx_payments_order', table_name='payments')
    op.drop_index('idx_order_items_order', table_name='order_items')
    op.drop_index('idx_orders_status', table_name='orders')
    op.drop_index('idx_orders_user', table_name='orders')
    op.drop_index('idx_products_category', table_name='products')
    op.drop_index('idx_products_sku', table_name='products')
    op.drop_index('idx_users_email', table_name='users')
    
    # Drop tables
    op.drop_table('addresses')
    op.drop_table('user_preferences')
    op.drop_table('wishlist_items')
    op.drop_table('wishlists')
    op.drop_table('reviews')
    op.drop_table('payments')
    op.drop_table('order_items')
    op.drop_table('orders')
    op.drop_table('products')
    op.drop_table('categories')
    op.drop_table('users')
    op.drop_table('currencies')
    
    # Drop enum types
    op.execute("DROP TYPE delivery_method")
    op.execute("DROP TYPE payment_provider")
    op.execute("DROP TYPE payment_status")
    op.execute("DROP TYPE order_status")
    op.execute("DROP TYPE user_role")
