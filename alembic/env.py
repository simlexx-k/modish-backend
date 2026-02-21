"""
Alembic environment configuration for Modish Mix Store Backend
"""

import asyncio
from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

# Import your models here to ensure they are registered with SQLAlchemy
from app.db.database import Base
from app.models.user import User, UserPreferences, Address
from app.models.product import Product, Category, InventoryHistory, StockReservation
from app.models.order import Order, OrderItem
from app.models.payment import Payment
from app.models.review import Review
from app.models.coupon import Coupon, CouponUsage, DiscountRule, DiscountType, CouponStatus
from app.models.product_variants import ProductVariant, VariantAttribute, VariantAttributeValue, VariantInventoryHistory, VariantStockReservation, VariantType
from app.models.product_media import ProductMedia, MediaProcessingJob, MediaOptimizationProfile, MediaUsage, MediaType, ImageFormat, MediaStatus
from app.models.notification import Notification, NotificationTemplate
from app.models.wishlist import Wishlist, WishlistItem
from app.models.currency import Currency
from app.models.tax import TaxRate, TaxCalculation, VATReturn, VATTransaction, TaxCertificate, TaxExemption, TaxType, TaxStatus
from app.models.tenant import Tenant, TenantConfiguration, TenantUser

# Import your configuration
from app.core.config import settings

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def get_url():
    """Get database URL from settings"""
    return settings.DATABASE_URL


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Run migrations with the given connection"""
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations in async mode"""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
