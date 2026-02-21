"""
Order management endpoints for Modish Mix Store Backend
"""

import json

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from typing import List, Optional
from decimal import Decimal
from datetime import datetime

from app.db.database import get_db
from app.models.user import User, UserRole
from app.models.order import Order, OrderItem, OrderStatus
from app.models.payment import Payment, PaymentStatus
from app.models.product import Product
from app.schemas.order import (
    OrderCreate, OrderUpdate, OrderResponse, CheckoutRequest, CheckoutResponse,
    OrderActionRequest, OrderActionResponse
)
from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

# Admin router for admin-only operations
admin_router = APIRouter()

ITEM_LOAD_OPTIONS = (
    selectinload(Order.items).selectinload(OrderItem.product),
    selectinload(Order.items).selectinload(OrderItem.variant),
)


def _attach_item_metadata(item) -> None:
    product = getattr(item, "product", None)
    if product is not None:
        setattr(item, "product_name", getattr(product, "name", None))
        setattr(item, "product_slug", getattr(product, "slug", None))
        setattr(item, "product_brand", getattr(product, "brand", None))

    variant = getattr(item, "variant", None)
    if variant is not None:
        setattr(item, "variant_name", getattr(variant, "name", None))
        setattr(item, "variant_data", getattr(variant, "variant_data", None))


def _hydrate_order(order: Order) -> None:
    for item in getattr(order, "items", []) or []:
        _attach_item_metadata(item)


def _order_status(order: Order) -> str:
    raw = getattr(order, "status", "")
    return raw.value if hasattr(raw, "value") else str(raw)


async def _load_user_order_with_items(db: AsyncSession, user_id: int, order_id: int) -> Optional[Order]:
    result = await db.execute(
        select(Order)
        .options(*ITEM_LOAD_OPTIONS)
        .where(
            Order.id == order_id,
            Order.user_id == user_id,
        )
    )
    order = result.scalar_one_or_none()
    if order:
        _hydrate_order(order)
    return order


@router.post("/checkout", response_model=CheckoutResponse, status_code=status.HTTP_201_CREATED)
async def checkout(
    checkout_data: CheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Checkout cart and create order"""
    try:
        # Get user's cart (draft order)
        result = await db.execute(
            select(Order).where(
                Order.user_id == current_user.id,
                Order.status == OrderStatus.DRAFT.value
            )
        )
        cart = result.scalar_one_or_none()
        
        if not cart:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cart is empty"
            )
        
        # Get cart items
        result = await db.execute(
            select(OrderItem).where(OrderItem.order_id == cart.id)
        )
        cart_items = result.scalars().all()
        
        if not cart_items:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cart is empty"
            )
        
        # Calculate total amount
        total_amount = sum(item.total_price for item in cart_items)
        
        # Update cart to order
        await db.execute(
            update(Order)
            .where(Order.id == cart.id)
            .values(
                status=OrderStatus.PENDING_PAYMENT.value,
                delivery_method=checkout_data.delivery_method,
                pickup_location_id=checkout_data.pickup_location_id,
                delivery_address_id=checkout_data.delivery_address_id,
                notes=checkout_data.notes,
                currency=checkout_data.currency,
                total_amount=total_amount,
                exchange_rate_applied=Decimal('1.0')  # Default for now
            )
        )
        
        await db.commit()

        order_result = await db.execute(
            select(Order)
            .options(*ITEM_LOAD_OPTIONS)
            .where(Order.id == cart.id)
        )
        order = order_result.scalar_one_or_none()
        if not order:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to load order after checkout"
            )

        _hydrate_order(order)

        logger.info(f"Order created from cart: {order.order_number}")

        return CheckoutResponse(
            order=order,
            message="Order created successfully. Please proceed to payment."
        )
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Checkout error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Checkout failed"
        )

@router.get("/", response_model=List[OrderResponse])
async def list_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[OrderStatus] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List user's orders"""
    try:
        # Build query
        query = select(Order).where(Order.user_id == current_user.id)
        
        if status:
            query = query.where(Order.status == status)
        
        # Apply pagination, eager loading and ordering
        query = (
            query.options(*ITEM_LOAD_OPTIONS)
            .order_by(Order.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        
        result = await db.execute(query)
        orders = result.unique().scalars().all()

        for order in orders:
            _hydrate_order(order)
        
        return orders
        
    except Exception as e:
        logger.error(f"Order listing error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve orders"
        )

@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get order by ID"""
    try:
        result = await db.execute(
            select(Order)
            .options(*ITEM_LOAD_OPTIONS)
            .where(
                Order.id == order_id,
                Order.user_id == current_user.id
            )
        )
        order = result.scalar_one_or_none()
        
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )

        _hydrate_order(order)

        return order
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Order retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve order"
        )

@router.patch("/{order_id}", response_model=OrderResponse)
async def update_order(
    order_id: int,
    order_update: OrderUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update order (limited fields)"""
    try:
        # Get order and verify ownership
        result = await db.execute(
            select(Order).where(
                Order.id == order_id,
                Order.user_id == current_user.id
            )
        )
        order = result.scalar_one_or_none()
        
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )
        
        # Only allow certain updates
        update_data = {}
        if order_update.notes is not None:
            update_data["notes"] = order_update.notes
        
        if update_data:
            await db.execute(
                update(Order)
                .where(Order.id == order_id)
                .values(**update_data)
            )
            await db.commit()
        
        order_result = await db.execute(
            select(Order)
            .options(*ITEM_LOAD_OPTIONS)
            .where(
                Order.id == order_id,
                Order.user_id == current_user.id
            )
        )
        order = order_result.scalar_one_or_none()
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )

        _hydrate_order(order)

        logger.info(f"Order updated: {order.order_number}")

        return order
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Order update error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Order update failed"
        )

# Customer order actions
@router.post("/{order_id}/cancel", response_model=OrderActionResponse)
async def cancel_order(
    order_id: int,
    action_data: Optional[OrderActionRequest] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Cancel an order before it is paid/fulfilled."""
    try:
        order = await _load_user_order_with_items(db, current_user.id, order_id)
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found",
            )

        current_status = _order_status(order)
        if current_status == OrderStatus.CANCELLED.value:
            return OrderActionResponse(
                order=order,
                action="cancel",
                message="Order is already cancelled.",
            )

        cancellable_statuses = {
            OrderStatus.DRAFT.value,
            OrderStatus.PENDING_PAYMENT.value,
        }
        if current_status not in cancellable_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only draft or pending payment orders can be cancelled.",
            )

        audit_note = f"[CUSTOMER_CANCELLED] {datetime.utcnow().isoformat()}"
        reason = (action_data.reason if action_data else "") or ""
        if reason.strip():
            audit_note = f"{audit_note} reason={reason.strip()}"
        next_notes = "\n".join(filter(None, [order.notes, audit_note]))

        await db.execute(
            update(Order)
            .where(Order.id == order_id, Order.user_id == current_user.id)
            .values(
                status=OrderStatus.CANCELLED.value,
                notes=next_notes,
            )
        )

        await db.execute(
            update(Payment)
            .where(
                Payment.order_id == order_id,
                Payment.status.in_([PaymentStatus.PENDING.value, PaymentStatus.PROCESSING.value]),
            )
            .values(status=PaymentStatus.CANCELLED.value)
        )

        await db.commit()

        updated_order = await _load_user_order_with_items(db, current_user.id, order_id)
        if not updated_order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found",
            )

        logger.info(f"Order cancelled by customer: {updated_order.order_number}")
        return OrderActionResponse(
            order=updated_order,
            action="cancel",
            message="Order cancelled successfully.",
        )
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Order cancel error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to cancel order",
        )


@router.post("/{order_id}/refund-request", response_model=OrderActionResponse)
async def request_order_refund(
    order_id: int,
    action_data: Optional[OrderActionRequest] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Request a refund for a paid/fulfilled order."""
    try:
        order = await _load_user_order_with_items(db, current_user.id, order_id)
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found",
            )

        current_status = _order_status(order)
        if current_status == OrderStatus.REFUNDED.value:
            return OrderActionResponse(
                order=order,
                action="refund",
                message="Order is already marked as refunded.",
            )

        refundable_statuses = {
            OrderStatus.PAID.value,
            OrderStatus.FULFILLING.value,
            OrderStatus.FULFILLED.value,
        }
        if current_status not in refundable_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only paid or fulfilled orders can request refunds.",
            )

        reason = (action_data.reason if action_data else "") or ""
        refund_payload = {
            "requested_at": datetime.utcnow().isoformat(),
            "requested_by": current_user.id,
            "reason": reason.strip() or None,
            "source": "customer_portal",
        }
        audit_note = f"[CUSTOMER_REFUND_REQUEST] {refund_payload['requested_at']}"
        if refund_payload["reason"]:
            audit_note = f"{audit_note} reason={refund_payload['reason']}"
        next_notes = "\n".join(filter(None, [order.notes, audit_note]))

        await db.execute(
            update(Order)
            .where(Order.id == order_id, Order.user_id == current_user.id)
            .values(
                status=OrderStatus.REFUNDED.value,
                notes=next_notes,
            )
        )

        payment_result = await db.execute(select(Payment).where(Payment.order_id == order_id))
        payments = payment_result.scalars().all()
        for payment in payments:
            if payment.status == PaymentStatus.REFUNDED.value:
                continue

            raw_metadata = {}
            if payment.payment_metadata:
                try:
                    raw_metadata = json.loads(payment.payment_metadata)
                except Exception:
                    raw_metadata = {"raw": payment.payment_metadata}
            raw_metadata["refund_request"] = refund_payload

            payment.status = PaymentStatus.REFUNDED.value
            payment.payment_metadata = json.dumps(raw_metadata)

        await db.commit()

        updated_order = await _load_user_order_with_items(db, current_user.id, order_id)
        if not updated_order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found",
            )

        logger.info(f"Refund requested by customer: {updated_order.order_number}")
        return OrderActionResponse(
            order=updated_order,
            action="refund",
            message="Refund request captured successfully.",
        )
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Refund request error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to request refund",
        )


# Admin endpoints
@admin_router.get("/", response_model=List[OrderResponse])
async def list_all_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[OrderStatus] = None,
    user_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List all orders (admin only)"""
    if current_user.role not in [UserRole.ADMIN, UserRole.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    try:
        # Build query
        query = select(Order)
        
        if status:
            query = query.where(Order.status == status)
        
        if user_id:
            query = query.where(Order.user_id == user_id)
        
        # Apply pagination, eager loading and ordering
        query = (
            query.options(*ITEM_LOAD_OPTIONS)
            .order_by(Order.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        
        result = await db.execute(query)
        orders = result.unique().scalars().all()

        for order in orders:
            _hydrate_order(order)
        
        return orders
        
    except Exception as e:
        logger.error(f"Admin order listing error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve orders"
        )


@admin_router.get("/{order_id}", response_model=OrderResponse)
async def get_order_admin(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get a single order by ID (admin only)."""
    if current_user.role not in [UserRole.ADMIN, UserRole.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )

    try:
        result = await db.execute(
            select(Order)
            .options(*ITEM_LOAD_OPTIONS)
            .where(Order.id == order_id)
        )
        order = result.scalar_one_or_none()

        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )

        _hydrate_order(order)
        return order
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Admin order retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve order"
        )

@admin_router.patch("/{order_id}", response_model=OrderResponse)
async def update_order_admin(
    order_id: int,
    order_update: OrderUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update order (admin only)"""
    if current_user.role not in [UserRole.ADMIN, UserRole.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    try:
        # Get order
        result = await db.execute(select(Order).where(Order.id == order_id))
        order = result.scalar_one_or_none()
        
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )
        
        # Update order
        update_data = order_update.dict(exclude_unset=True)
        if update_data:
            await db.execute(
                update(Order)
                .where(Order.id == order_id)
                .values(**update_data)
            )
            await db.commit()
        
        order_result = await db.execute(
            select(Order)
            .options(*ITEM_LOAD_OPTIONS)
            .where(Order.id == order_id)
        )
        order = order_result.scalar_one_or_none()
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found"
            )

        _hydrate_order(order)

        logger.info(f"Order updated by admin {current_user.email}: {order.order_number}")

        return order
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Admin order update error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Order update failed"
        )
