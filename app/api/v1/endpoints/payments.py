"""
Payment endpoints for Modish Mix Store Backend
"""

import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, update, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger
from app.db.database import get_db
from app.models.order import Order, OrderStatus
from app.models.payment import Payment, PaymentProvider, PaymentStatus
from app.models.user import User, UserRole
from app.schemas.payment import PaymentCreate, PaymentResponse, PaymentStatusUpdate
from app.services.mpesa_service import MpesaGatewayError, mpesa_service


def _coerce_decimal(value: Optional[Decimal], fallback: Decimal) -> Decimal:
    if value is None:
        return fallback
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except Exception:
        return fallback


def _extract_mpesa_receipt(payload: Dict[str, Any]) -> Optional[str]:
    try:
        items = payload.get("CallbackMetadata", {}).get("Item", [])
        for item in items:
            if item.get("Name") == "MpesaReceiptNumber":
                value = item.get("Value")
                return str(value) if value is not None else None
    except AttributeError:
        return None
    return None


def _normalize_result_code(value: Any) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return None


def _load_payment_metadata(raw_metadata: Optional[str]) -> Dict[str, Any]:
    if not raw_metadata:
        return {}
    try:
        parsed = json.loads(raw_metadata)
        if isinstance(parsed, dict):
            return parsed
        return {"raw_metadata": parsed}
    except Exception:
        return {"raw_metadata": raw_metadata}


def _merge_mpesa_metadata(
    existing_metadata: Optional[str],
    *,
    event_name: str,
    payload: Dict[str, Any],
) -> str:
    metadata = _load_payment_metadata(existing_metadata)
    callbacks = metadata.get("mpesa_events")
    if not isinstance(callbacks, list):
        callbacks = []

    timestamp = datetime.now(timezone.utc).isoformat()
    callbacks.append({"event": event_name, "timestamp": timestamp, "payload": payload})
    metadata["mpesa_events"] = callbacks[-20:]
    metadata["last_mpesa_event"] = {"event": event_name, "timestamp": timestamp, "payload": payload}
    return json.dumps(metadata)

router = APIRouter()
logger = get_logger(__name__)

# Admin router for admin-only operations
admin_router = APIRouter()
_payment_schema_initialized = False
MPESA_SYNC_COOLDOWN_SECONDS = 20


async def _table_exists(db: AsyncSession, table_name: str) -> bool:
    result = await db.execute(text(f"SELECT to_regclass('public.{table_name}')"))
    return bool(result.scalar())


async def _ensure_payment_schema(db: AsyncSession) -> None:
    """Create minimal payments schema when missing."""
    global _payment_schema_initialized
    if _payment_schema_initialized:
        return

    try:
        if await _table_exists(db, "payments"):
            _payment_schema_initialized = True
            return

        # payments depend on orders; if missing, checkout/cart schema is incomplete
        if not await _table_exists(db, "orders"):
            logger.error("Orders table missing; unable to initialize payments schema.")
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Orders table missing")

        logger.info("Payments schema missing. Creating payments table and enums.")

        await db.execute(text("""
            DO $$ BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'payment_status') THEN
                    CREATE TYPE payment_status AS ENUM ('pending', 'processing', 'completed', 'failed', 'cancelled', 'refunded');
                END IF;
                IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'payment_provider') THEN
                    CREATE TYPE payment_provider AS ENUM ('mpesa', 'stripe', 'airtel_money', 'equitel', 'cash');
                END IF;
            END $$;
        """))

        await db.execute(text("""
            CREATE TABLE IF NOT EXISTS payments (
                id BIGSERIAL PRIMARY KEY,
                order_id BIGINT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                amount NUMERIC(12, 2) NOT NULL,
                currency CHAR(3) NOT NULL DEFAULT 'KES',
                exchange_rate NUMERIC(10, 6) NOT NULL DEFAULT 1.0,
                provider payment_provider NOT NULL,
                status payment_status NOT NULL DEFAULT 'pending',
                transaction_id VARCHAR(255) UNIQUE,
                mpesa_transaction_id VARCHAR(255),
                phone_number VARCHAR(20),
                reference VARCHAR(255),
                description TEXT,
                payment_metadata TEXT,
                created_at TIMESTAMPTZ DEFAULT now(),
                updated_at TIMESTAMPTZ DEFAULT now()
            );
        """))

        await db.execute(text("CREATE INDEX IF NOT EXISTS idx_payments_order ON payments(order_id);"))
        await db.execute(text("CREATE INDEX IF NOT EXISTS idx_payments_status ON payments(status);"))
        await db.execute(text("CREATE INDEX IF NOT EXISTS idx_payments_provider ON payments(provider);"))
        await db.execute(text("CREATE INDEX IF NOT EXISTS idx_payments_transaction ON payments(transaction_id);"))
        await db.execute(text("CREATE INDEX IF NOT EXISTS idx_payments_mpesa ON payments(mpesa_transaction_id);"))
        await db.execute(text("CREATE INDEX IF NOT EXISTS idx_payments_phone ON payments(phone_number);"))
        await db.execute(text("CREATE INDEX IF NOT EXISTS idx_payments_currency ON payments(currency);"))

        await db.commit()
        _payment_schema_initialized = True
        logger.info("Payments schema created successfully.")
    except HTTPException:
        await db.rollback()
        raise
    except Exception as exc:
        await db.rollback()
        logger.error("Failed to initialize payments schema", exc_info=exc)
        raise


async def _resolve_mpesa_payment_by_checkout_id(
    db: AsyncSession,
    checkout_request_id: Optional[str],
) -> Optional[Payment]:
    if not checkout_request_id:
        return None
    result = await db.execute(
        select(Payment).where(
            Payment.provider == PaymentProvider.MPESA.value,
            Payment.mpesa_transaction_id == checkout_request_id,
        )
    )
    return result.scalar_one_or_none()


async def _apply_mpesa_payment_outcome(
    db: AsyncSession,
    *,
    payment: Payment,
    payload: Dict[str, Any],
    event_name: str,
    result_code: Optional[int],
    checkout_request_id: Optional[str] = None,
) -> None:
    if checkout_request_id:
        payment.mpesa_transaction_id = checkout_request_id

    receipt_number = _extract_mpesa_receipt(payload)
    if receipt_number:
        payment.transaction_id = receipt_number

    if result_code == 0:
        payment.status = PaymentStatus.COMPLETED.value
        await db.execute(
            update(Order)
            .where(Order.id == payment.order_id)
            .values(status=OrderStatus.PAID.value)
        )
    elif result_code is None:
        payment.status = PaymentStatus.PROCESSING.value
    else:
        payment.status = PaymentStatus.FAILED.value

    payment.payment_metadata = _merge_mpesa_metadata(
        payment.payment_metadata,
        event_name=event_name,
        payload=payload,
    )


async def _sync_mpesa_processing_payment(
    db: AsyncSession,
    *,
    payment: Payment,
    event_name: str,
) -> None:
    if payment.provider != PaymentProvider.MPESA.value:
        return
    if payment.status not in [PaymentStatus.PENDING.value, PaymentStatus.PROCESSING.value]:
        return
    if not payment.mpesa_transaction_id:
        return

    metadata = _load_payment_metadata(payment.payment_metadata)
    now = datetime.now(timezone.utc)
    last_sync_attempt_at = metadata.get("last_sync_attempt_at")
    if isinstance(last_sync_attempt_at, str):
        try:
            last_attempt = datetime.fromisoformat(last_sync_attempt_at)
            if last_attempt.tzinfo is None:
                last_attempt = last_attempt.replace(tzinfo=timezone.utc)
            elapsed = (now - last_attempt).total_seconds()
            if elapsed < MPESA_SYNC_COOLDOWN_SECONDS:
                return
        except ValueError:
            pass

    try:
        query_result = await mpesa_service.query_stk_status(
            checkout_request_id=payment.mpesa_transaction_id
        )
    except MpesaGatewayError as exc:
        metadata["last_sync_attempt_at"] = now.isoformat()
        metadata["last_sync_error"] = str(exc)
        payment.payment_metadata = json.dumps(metadata)
        await db.commit()
        await db.refresh(payment)
        logger.warning(
            "Unable to sync M-Pesa payment status",
            extra={"payment_id": payment.id, "reason": str(exc)},
        )
        return

    payload = query_result.payload or {}
    result_code = _normalize_result_code(payload.get("ResultCode"))

    await _apply_mpesa_payment_outcome(
        db,
        payment=payment,
        payload=payload,
        event_name=event_name,
        result_code=result_code,
        checkout_request_id=payment.mpesa_transaction_id,
    )
    updated_metadata = _load_payment_metadata(payment.payment_metadata)
    updated_metadata["last_sync_attempt_at"] = now.isoformat()
    updated_metadata["last_sync_error"] = None
    payment.payment_metadata = json.dumps(updated_metadata)
    await db.commit()
    await db.refresh(payment)

@router.post("/mpesa", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
async def create_mpesa_payment(
    payment_data: PaymentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create M-Pesa payment"""
    try:
        await _ensure_payment_schema(db)
        # Validate order exists and belongs to user
        result = await db.execute(
            select(Order).where(
                Order.id == payment_data.order_id,
                Order.user_id == current_user.id,
                Order.status == OrderStatus.PENDING_PAYMENT.value
            )
        )
        order = result.scalar_one_or_none()
        
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found or not ready for payment"
            )
        
        # Idempotent behavior: return existing in-progress payment for this order.
        existing = await db.execute(
            select(Payment).where(
                Payment.order_id == order.id,
                Payment.status.in_([PaymentStatus.PENDING.value, PaymentStatus.PROCESSING.value])
            )
        )
        existing_payment = existing.scalar_one_or_none()
        if existing_payment:
            logger.info("Returning existing M-Pesa payment in progress", extra={"payment_id": existing_payment.id})
            return existing_payment

        amount = _coerce_decimal(payment_data.amount, order.total_amount or Decimal("0"))
        if amount <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Payment amount must be greater than zero"
            )

        currency = (payment_data.currency or order.currency or "KES").upper()
        exchange_rate = _coerce_decimal(payment_data.exchange_rate, order.exchange_rate_applied or Decimal("1"))

        reference = payment_data.reference or f"ORDER-{order.order_number}-MPESA"
        phone_number = payment_data.phone_number or current_user.phone
        if not phone_number:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phone number required for M-Pesa payment",
            )

        # Create payment record
        new_payment = Payment(
            order_id=payment_data.order_id,
            amount=amount,
            currency=currency,
            exchange_rate=exchange_rate,
            provider=PaymentProvider.MPESA.value,
            status=PaymentStatus.PENDING.value,
            phone_number=phone_number,
            reference=reference,
            description=payment_data.description or f"M-Pesa payment for order {order.order_number}"
        )

        db.add(new_payment)
        await db.flush()

        try:
            gateway_response = await mpesa_service.initiate_stk_push(
                payment_id=new_payment.id,
                amount=float(amount),
                phone_number=phone_number,
                reference=order.order_number,
                description=new_payment.description or "Order payment",
            )
        except MpesaGatewayError as exc:
            await db.rollback()
            logger.error("M-Pesa gateway error", exc_info=exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc) or "M-Pesa gateway error",
            ) from exc

        payload = gateway_response.payload or {}
        new_payment.payment_metadata = json.dumps(
            {
                "mode": gateway_response.mode,
                "payload": payload,
            }
        )
        checkout_request_id = payload.get("CheckoutRequestID")
        if checkout_request_id:
            new_payment.mpesa_transaction_id = checkout_request_id

        if gateway_response.mode == "simulated" and gateway_response.status == "completed":
            new_payment.status = PaymentStatus.COMPLETED.value
            await db.execute(
                update(Order)
                .where(Order.id == order.id)
                .values(status=OrderStatus.PAID.value)
            )
        else:
            new_payment.status = PaymentStatus.PROCESSING.value

        await db.commit()
        await db.refresh(new_payment)

        logger.info("M-Pesa payment initiated", extra={"payment_id": new_payment.id})

        return new_payment
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"M-Pesa payment creation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Payment creation failed"
        )

@router.post("/stripe", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
async def create_stripe_payment(
    payment_data: PaymentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create Stripe payment"""
    try:
        await _ensure_payment_schema(db)
        # Validate order exists and belongs to user
        result = await db.execute(
            select(Order).where(
                Order.id == payment_data.order_id,
                Order.user_id == current_user.id,
                Order.status == OrderStatus.PENDING_PAYMENT.value
            )
        )
        order = result.scalar_one_or_none()
        
        if not order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found or not ready for payment"
            )
        
        # Idempotent behavior: return existing in-progress payment for this order.
        existing = await db.execute(
            select(Payment).where(
                Payment.order_id == order.id,
                Payment.status.in_([PaymentStatus.PENDING.value, PaymentStatus.PROCESSING.value])
            )
        )
        existing_payment = existing.scalar_one_or_none()
        if existing_payment:
            logger.info("Returning existing Stripe payment in progress", extra={"payment_id": existing_payment.id})
            return existing_payment

        amount = _coerce_decimal(payment_data.amount, order.total_amount or Decimal("0"))
        if amount <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Payment amount must be greater than zero"
            )

        currency = (payment_data.currency or order.currency or "KES").upper()
        exchange_rate = _coerce_decimal(payment_data.exchange_rate, order.exchange_rate_applied or Decimal("1"))
        reference = payment_data.reference or f"ORDER-{order.order_number}-STRIPE"

        # Create payment record
        new_payment = Payment(
            order_id=payment_data.order_id,
            amount=amount,
            currency=currency,
            exchange_rate=exchange_rate,
            provider=PaymentProvider.STRIPE.value,
            status=PaymentStatus.PENDING.value,
            reference=reference,
            description=payment_data.description or f"Stripe payment for order {order.order_number}"
        )
        
        db.add(new_payment)
        await db.commit()
        await db.refresh(new_payment)
        
        # TODO: Integrate with Stripe API for payment intent
        # For now, simulate payment initiation
        
        logger.info(f"Stripe payment initiated: {new_payment.id}")
        
        return new_payment
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Stripe payment creation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Payment creation failed"
        )


@router.post("/mpesa/callback")
async def mpesa_callback(
    callback_data: dict,
    db: AsyncSession = Depends(get_db),
):
    """Handle Safaricom M-Pesa STK callback."""
    try:
        await _ensure_payment_schema(db)
        raw_payload = callback_data or {}
        stk_callback = raw_payload.get("Body", {}).get("stkCallback") or raw_payload.get("stkCallback")
        if isinstance(stk_callback, dict):
            raw_payload = stk_callback

        checkout_request_id = raw_payload.get("CheckoutRequestID")
        result_code = _normalize_result_code(raw_payload.get("ResultCode"))

        payment = await _resolve_mpesa_payment_by_checkout_id(db, checkout_request_id)
        if not payment:
            logger.warning(
                "M-Pesa callback received for unknown checkout request",
                extra={"checkout_request_id": checkout_request_id},
            )
            return {"ResultCode": 0, "ResultDesc": "Accepted"}

        await _apply_mpesa_payment_outcome(
            db,
            payment=payment,
            payload=raw_payload,
            event_name="mpesa_callback",
            result_code=result_code,
            checkout_request_id=checkout_request_id,
        )
        await db.commit()

        logger.info(
            "M-Pesa callback processed",
            extra={
                "payment_id": payment.id,
                "checkout_request_id": checkout_request_id,
                "result_code": result_code,
                "status": payment.status,
            },
        )
        return {"ResultCode": 0, "ResultDesc": "Accepted"}
    except Exception as exc:
        await db.rollback()
        logger.error("M-Pesa callback processing error", exc_info=exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process M-Pesa callback",
        )

@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(
    payment_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get payment by ID"""
    try:
        await _ensure_payment_schema(db)
        result = await db.execute(
            select(Payment).join(Order).where(
                Payment.id == payment_id,
                Order.user_id == current_user.id
            )
        )
        payment = result.scalar_one_or_none()
        
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment not found"
            )

        await _sync_mpesa_processing_payment(
            db,
            payment=payment,
            event_name="get_payment_sync",
        )
        
        return payment
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Payment retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve payment"
        )


@router.post("/mpesa/{payment_id}/sync", response_model=PaymentResponse)
async def sync_mpesa_payment(
    payment_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Force an M-Pesa status sync for an in-progress payment."""
    try:
        await _ensure_payment_schema(db)
        result = await db.execute(
            select(Payment).join(Order).where(
                Payment.id == payment_id,
                Order.user_id == current_user.id,
            )
        )
        payment = result.scalar_one_or_none()
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment not found",
            )

        await _sync_mpesa_processing_payment(
            db,
            payment=payment,
            event_name="manual_mpesa_sync",
        )
        return payment
    except HTTPException:
        raise
    except Exception as exc:
        await db.rollback()
        logger.error("M-Pesa payment sync error", exc_info=exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to sync M-Pesa payment status",
        )

@router.post("/{payment_id}/webhook")
async def payment_webhook(
    payment_id: int,
    webhook_data: dict,
    db: AsyncSession = Depends(get_db)
):
    """Handle payment webhook from payment providers"""
    try:
        await _ensure_payment_schema(db)
        # Get payment
        result = await db.execute(select(Payment).where(Payment.id == payment_id))
        payment = result.scalar_one_or_none()
        
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment not found"
            )
        
        raw_payload = webhook_data or {}
        mpesa_callback = raw_payload.get("Body", {}).get("stkCallback")
        if isinstance(mpesa_callback, dict):
            raw_payload = mpesa_callback

        checkout_request_id = raw_payload.get("CheckoutRequestID") or payment.mpesa_transaction_id
        result_code = _normalize_result_code(raw_payload.get("ResultCode"))
        if result_code is None and "status" in webhook_data:
            status_payload = str(webhook_data.get("status", "")).lower()
            if status_payload == "success":
                result_code = 0
            elif status_payload == "failed":
                result_code = 1

        await _apply_mpesa_payment_outcome(
            db,
            payment=payment,
            payload=raw_payload,
            event_name="generic_webhook",
            result_code=result_code,
            checkout_request_id=checkout_request_id,
        )
        
        await db.commit()
        
        logger.info(
            "Payment webhook processed",
            extra={"payment_id": payment_id, "status": payment.status, "result_code": result_code},
        )
        
        return {"message": "Webhook processed successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Payment webhook error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Webhook processing failed"
        )

# ============================================================================
# ADMIN ENDPOINTS
# ============================================================================

@admin_router.get("/", response_model=List[PaymentResponse])
async def list_all_payments(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    payment_status: Optional[PaymentStatus] = Query(None, alias="status"),
    provider: Optional[PaymentProvider] = None,
    db: AsyncSession = Depends(get_db)
):
    """List all payments (Admin only)"""
    try:
        await _ensure_payment_schema(db)
        query = select(Payment)
        
        if payment_status:
            query = query.where(Payment.status == payment_status)
        if provider:
            query = query.where(Payment.provider == provider)
            
        query = query.order_by(Payment.created_at.desc()).offset(skip).limit(limit)
        
        result = await db.execute(query)
        payments = result.scalars().all()
        
        return payments
        
    except Exception as e:
        logger.error(f"Admin payment listing error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve payments"
        )

@admin_router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment_admin(
    payment_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get payment by ID (Admin only)"""
    try:
        await _ensure_payment_schema(db)
        result = await db.execute(
            select(Payment).where(Payment.id == payment_id)
        )
        payment = result.scalar_one_or_none()
        
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment not found"
            )
        
        return payment
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Admin payment retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve payment"
        )

@admin_router.put("/{payment_id}/status", response_model=PaymentResponse)
async def update_payment_status(
    payment_id: int,
    status_update: PaymentStatusUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update payment status (Admin only)"""
    try:
        await _ensure_payment_schema(db)
        result = await db.execute(
            select(Payment).where(Payment.id == payment_id)
        )
        payment = result.scalar_one_or_none()
        
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment not found"
            )
        
        # Update payment status
        await db.execute(
            update(Payment)
            .where(Payment.id == payment_id)
            .values(
                status=status_update.status,
                payment_metadata=status_update.metadata,
                transaction_id=status_update.transaction_id
            )
        )
        
        await db.commit()
        
        # Refresh payment object
        result = await db.execute(
            select(Payment).where(Payment.id == payment_id)
        )
        updated_payment = result.scalar_one_or_none()
        
        logger.info(f"Payment status updated: {payment_id}, new status: {status_update.status}")
        
        return updated_payment
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Admin payment status update error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update payment status"
        )


@admin_router.post("/{payment_id}/sync-mpesa", response_model=PaymentResponse)
async def sync_mpesa_payment_admin(
    payment_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Force M-Pesa status sync for a payment (admin only)."""
    if current_user.role not in [UserRole.ADMIN, UserRole.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )

    try:
        await _ensure_payment_schema(db)
        result = await db.execute(
            select(Payment).where(Payment.id == payment_id)
        )
        payment = result.scalar_one_or_none()
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment not found"
            )

        await _sync_mpesa_processing_payment(
            db,
            payment=payment,
            event_name="admin_mpesa_sync",
        )
        return payment
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Admin M-Pesa sync error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to sync payment status"
        )

@router.get("/order/{order_id}", response_model=List[PaymentResponse])
async def get_order_payments(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get all payments for an order"""
    try:
        await _ensure_payment_schema(db)
        # Verify order ownership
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
        
        # Get payments
        result = await db.execute(
            select(Payment).where(Payment.order_id == order_id)
        )
        payments = result.scalars().all()

        for payment in payments:
            await _sync_mpesa_processing_payment(
                db,
                payment=payment,
                event_name="get_order_payments_sync",
            )
        
        return payments
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Order payments retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve order payments"
        )
