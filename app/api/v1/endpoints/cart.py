"""
Shopping cart endpoints for Modish Mix Store Backend
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, and_, text
from sqlalchemy.orm import selectinload
from typing import List, Optional
from decimal import Decimal
from datetime import datetime

from app.db.database import get_db
from app.models.user import User
from app.models.product import Product
from app.models.product_variants import ProductVariant
from app.models.order import Order, OrderItem, OrderStatus
from app.schemas.order import CartItemCreate, CartItemUpdate, CartItemResponse, CartResponse
from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


_order_schema_initialized = False


async def _ensure_order_schema(db: AsyncSession) -> None:
    """Create minimal orders/order_items schema if it does not exist."""
    global _order_schema_initialized
    if _order_schema_initialized:
        return

    try:
        if await _table_exists(db, "orders"):
            _order_schema_initialized = True
            return

        logger.info("Orders schema missing. Creating core order tables for cart support.")

        # Ensure enum types exist
        await db.execute(text("""
            DO $$ BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'order_status') THEN
                    CREATE TYPE order_status AS ENUM ('draft', 'pending_payment', 'paid', 'fulfilling', 'fulfilled', 'cancelled', 'refunded');
                END IF;
                IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'delivery_method') THEN
                    CREATE TYPE delivery_method AS ENUM ('local_pickup', 'courier', 'self_delivery');
                END IF;
            END $$;
        """))

        # Ensure supporting tables exist
        if not await _table_exists(db, "products"):
            logger.error("Products table not found; unable to initialize orders schema.")
            raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Products table missing")

        addresses_exists = await _table_exists(db, "addresses")
        variants_exists = await _table_exists(db, "product_variants")

        pickup_column = "pickup_location_id BIGINT"
        delivery_column = "delivery_address_id BIGINT"
        if addresses_exists:
            pickup_column += " REFERENCES addresses(id)"
            delivery_column += " REFERENCES addresses(id)"
        pickup_column += ","
        delivery_column += ","

        # Create orders table
        order_sql = f"""
            CREATE TABLE IF NOT EXISTS orders (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                order_number VARCHAR(50) NOT NULL UNIQUE,
                status order_status NOT NULL DEFAULT 'draft',
                total_amount NUMERIC(12, 2) NOT NULL DEFAULT 0,
                currency CHAR(3) NOT NULL DEFAULT 'KES',
                exchange_rate_applied NUMERIC(10, 6) NOT NULL DEFAULT 1.0,
                delivery_method delivery_method,
                {pickup_column}
                {delivery_column}
                notes TEXT,
                created_at TIMESTAMPTZ DEFAULT now(),
                updated_at TIMESTAMPTZ DEFAULT now()
            );
        """
        await db.execute(text(order_sql))

        # Create order_items table
        variant_fk = " REFERENCES product_variants(id)" if variants_exists else ""
        order_items_sql = f"""
            CREATE TABLE IF NOT EXISTS order_items (
                id BIGSERIAL PRIMARY KEY,
                order_id BIGINT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                product_id BIGINT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
                variant_id BIGINT{variant_fk},
                quantity INTEGER NOT NULL,
                unit_price NUMERIC(12, 2) NOT NULL,
                currency_at_time CHAR(3) NOT NULL DEFAULT 'KES',
                total_price NUMERIC(12, 2) NOT NULL,
                variant_data JSONB,
                created_at TIMESTAMPTZ DEFAULT now()
            );
        """
        await db.execute(text(order_items_sql))

        # Helpful indexes
        await db.execute(text("CREATE INDEX IF NOT EXISTS idx_orders_user_status ON orders(user_id, status);"))
        await db.execute(text("CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);"))

        await db.commit()
        _order_schema_initialized = True
        logger.info("Order tables created successfully.")
    except Exception as exc:
        await db.rollback()
        logger.error("Failed to initialize order schema", exc_info=exc)
        raise


async def _table_exists(db: AsyncSession, table_name: str) -> bool:
    result = await db.execute(text(f"SELECT to_regclass('public.{table_name}')"))
    return bool(result.scalar())


def _attach_item_metadata(item, product=None, variant=None) -> None:
    """Attach denormalized product and variant details to an order item."""
    product = product or getattr(item, "product", None)
    variant = variant or getattr(item, "variant", None)

    if product is not None:
        setattr(item, "product_name", getattr(product, "name", None))
        setattr(item, "product_slug", getattr(product, "slug", None))
        setattr(item, "product_brand", getattr(product, "brand", None))

    if variant is not None:
        setattr(item, "variant_name", getattr(variant, "name", None))
        setattr(item, "variant_data", getattr(variant, "variant_data", None))


async def _get_cart_items_with_details(db: AsyncSession, cart_id: int) -> List[OrderItem]:
    """Fetch cart items including related product and variant details."""
    result = await db.execute(
        select(OrderItem)
        .options(
            selectinload(OrderItem.product),
            selectinload(OrderItem.variant),
        )
        .where(OrderItem.order_id == cart_id)
    )
    items = result.scalars().all()
    for item in items:
        _attach_item_metadata(item)
    return items


async def _get_cart_item_with_details(db: AsyncSession, item_id: int) -> Optional[OrderItem]:
    """Fetch a single cart item with related product and variant details."""
    result = await db.execute(
        select(OrderItem)
        .options(
            selectinload(OrderItem.product),
            selectinload(OrderItem.variant),
        )
        .where(OrderItem.id == item_id)
    )
    item = result.scalar_one_or_none()
    if item:
        _attach_item_metadata(item)
    return item


async def _calculate_cart_total(db: AsyncSession, cart_id: int) -> Decimal:
    """Calculate the cart total directly from order items."""
    result = await db.execute(
        select(func.coalesce(func.sum(OrderItem.total_price), 0)).where(OrderItem.order_id == cart_id)
    )
    total = result.scalar()
    if total is None:
        return Decimal("0")
    if isinstance(total, Decimal):
        return total
    try:
        return Decimal(str(total))
    except Exception:
        return Decimal("0")

@router.get("/", response_model=CartResponse)
async def get_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get current user's shopping cart"""
    try:
        await _ensure_order_schema(db)
        # Get or create cart (draft order)
        result = await db.execute(
            select(Order).where(
                Order.user_id == current_user.id,
                Order.status == OrderStatus.DRAFT.value
            )
        )
        cart = result.scalar_one_or_none()
        
        if not cart:
            # Create new cart
            cart = Order(
                user_id=current_user.id,
                order_number=f"CART-{current_user.id}-{int(datetime.now().timestamp())}",
                status=OrderStatus.DRAFT.value,
                total_amount=Decimal('0.00'),
                currency="KES"
            )
            db.add(cart)
            await db.commit()
            await db.refresh(cart)
        
        # Load cart items with related metadata
        cart_items = await _get_cart_items_with_details(db, cart.id)

        # Calculate total dynamically to ensure consistency
        total_amount = sum((item.total_price or Decimal("0")) for item in cart_items)

        return CartResponse(
            id=cart.id,
            order_number=cart.order_number,
            total_amount=total_amount,
            currency=cart.currency,
            items=cart_items
        )
        
    except Exception as e:
        logger.error(f"Cart retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve cart"
        )

@router.post("/items", response_model=CartItemResponse, status_code=status.HTTP_201_CREATED)
async def add_to_cart(
    cart_item: CartItemCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Add item to cart"""
    try:
        await _ensure_order_schema(db)
        # Validate product exists and is active
        result = await db.execute(
            select(Product).where(
                Product.id == cart_item.product_id,
                Product.is_active == True
            )
        )
        product = result.scalar_one_or_none()
        
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found"
            )
        
        # Validate variant if provided
        variant = None
        if cart_item.variant_id:
            variant_result = await db.execute(
                select(ProductVariant).where(
                    ProductVariant.id == cart_item.variant_id,
                    ProductVariant.product_id == product.id
                )
            )
            variant = variant_result.scalar_one_or_none()
            if not variant:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid product variant"
                )
        
        # Get or create cart
        result = await db.execute(
            select(Order).where(
                Order.user_id == current_user.id,
                Order.status == OrderStatus.DRAFT.value
            )
        )
        cart = result.scalar_one_or_none()
        
        if not cart:
            cart = Order(
                user_id=current_user.id,
                order_number=f"CART-{current_user.id}-{int(datetime.now().timestamp())}",
                status=OrderStatus.DRAFT.value,
                total_amount=Decimal('0.00'),
                currency=product.currency
            )
            db.add(cart)
            await db.flush()
        else:
            cart.currency = cart.currency or product.currency
        
        # Determine price (variants override base price)
        unit_price = variant.base_price if variant else product.price
        
        # Check if item already exists in cart (match on product + variant)
        filters = [
            OrderItem.order_id == cart.id,
            OrderItem.product_id == cart_item.product_id,
        ]
        if cart_item.variant_id:
            filters.append(OrderItem.variant_id == cart_item.variant_id)
        else:
            filters.append(OrderItem.variant_id.is_(None))

        result = await db.execute(select(OrderItem).where(and_(*filters)))
        existing_item = result.scalar_one_or_none()

        if existing_item:
            # Update quantity and totals
            new_quantity = existing_item.quantity + cart_item.quantity
            new_total = unit_price * new_quantity

            await db.execute(
                update(OrderItem)
                .where(OrderItem.id == existing_item.id)
                .values(
                    quantity=new_quantity,
                    unit_price=unit_price,
                    total_price=new_total,
                    variant_id=variant.id if variant else None,
                    variant_data=variant.variant_data if variant else None,
                )
            )
            await db.flush()

            cart.total_amount = await _calculate_cart_total(db, cart.id)
            await db.commit()

            item = await _get_cart_item_with_details(db, existing_item.id)
            if not item:
                raise HTTPException(status_code=500, detail="Failed to load cart item")

            logger.info(f"Cart item quantity updated: {existing_item.id}")
            return item
        else:
            # Add new item
            new_item = OrderItem(
                order_id=cart.id,
                product_id=product.id,
                quantity=cart_item.quantity,
                unit_price=unit_price,
                currency_at_time=product.currency,
                total_price=unit_price * cart_item.quantity,
                variant_id=variant.id if variant else None,
                variant_data=variant.variant_data if variant else None,
            )

            db.add(new_item)
            await db.flush()

            cart.currency = product.currency
            cart.total_amount = await _calculate_cart_total(db, cart.id)
            await db.commit()

            item = await _get_cart_item_with_details(db, new_item.id)
            if not item:
                raise HTTPException(status_code=500, detail="Failed to load cart item")

            logger.info(f"New item added to cart: {new_item.id}")
            return item
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Add to cart error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to add item to cart"
        )

@router.patch("/items/{item_id}", response_model=CartItemResponse)
async def update_cart_item(
    item_id: int,
    cart_item_update: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update cart item quantity"""
    try:
        await _ensure_order_schema(db)
        # Get cart item and verify ownership
        result = await db.execute(
            select(OrderItem, Order).join(Order).where(
                OrderItem.id == item_id,
                Order.user_id == current_user.id,
                Order.status == OrderStatus.DRAFT.value
            )
        )
        item_data = result.first()
        
        if not item_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cart item not found"
            )
        
        cart_item, cart = item_data
        
        if cart_item_update.quantity <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quantity must be greater than zero"
            )

        new_total = cart_item.unit_price * cart_item_update.quantity

        await db.execute(
            update(OrderItem)
            .where(OrderItem.id == item_id)
            .values(
                quantity=cart_item_update.quantity,
                total_price=new_total
            )
        )
        await db.flush()

        cart.total_amount = await _calculate_cart_total(db, cart.id)
        await db.commit()

        item = await _get_cart_item_with_details(db, item_id)
        if not item:
            raise HTTPException(status_code=500, detail="Failed to load cart item")

        logger.info(f"Cart item updated: {item_id}")
        return item
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Cart item update error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update cart item"
        )

@router.delete("/items/{item_id}")
async def remove_cart_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Remove item from cart"""
    try:
        await _ensure_order_schema(db)
        # Get cart item and verify ownership
        result = await db.execute(
            select(OrderItem, Order).join(Order).where(
                OrderItem.id == item_id,
                Order.user_id == current_user.id,
                Order.status == OrderStatus.DRAFT.value
            )
        )
        item_data = result.first()

        if not item_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cart item not found"
            )

        cart_item, cart = item_data

        # Remove item
        await db.execute(delete(OrderItem).where(OrderItem.id == item_id))
        await db.flush()

        cart.total_amount = await _calculate_cart_total(db, cart.id)
        await db.commit()

        logger.info(f"Cart item removed: {item_id}")
        return {"message": "Item removed from cart"}
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Remove cart item error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to remove cart item"
        )

@router.delete("/")
async def clear_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Clear entire cart"""
    try:
        await _ensure_order_schema(db)
        # Get cart
        result = await db.execute(
            select(Order).where(
                Order.user_id == current_user.id,
                Order.status == OrderStatus.DRAFT.value
            )
        )
        cart = result.scalar_one_or_none()
        
        if cart:
            # Remove all cart items
            await db.execute(delete(OrderItem).where(OrderItem.order_id == cart.id))
            # Remove cart
            await db.execute(delete(Order).where(Order.id == cart.id))
            await db.commit()
            
            logger.info(f"Cart cleared for user: {current_user.email}")
        
        return {"message": "Cart cleared"}
        
    except Exception as e:
        await db.rollback()
        logger.error(f"Clear cart error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to clear cart"
        )
