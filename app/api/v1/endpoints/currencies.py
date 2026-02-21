"""
Currency management endpoints for Modish Mix Store Backend
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, insert
from typing import List, Optional
from decimal import Decimal
from datetime import datetime, timedelta

from app.db.database import get_db
from app.models.user import User, UserRole
from app.models.currency import Currency, ExchangeRate
from app.schemas.currency import (
    CurrencyResponse, ExchangeRateCreate, ExchangeRateResponse,
    CurrencyConversionRequest, CurrencyConversionResponse
)
from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

# Admin router for admin-only operations
admin_router = APIRouter()

@router.get("/", response_model=List[CurrencyResponse])
async def list_currencies(
    active_only: bool = Query(True, description="Show only active currencies"),
    db: AsyncSession = Depends(get_db)
):
    """List available currencies"""
    try:
        query = select(Currency)
        if active_only:
            query = query.where(Currency.is_active == True)
        
        query = query.order_by(Currency.is_default.desc(), Currency.code)
        
        result = await db.execute(query)
        currencies = result.scalars().all()
        
        return currencies
        
    except Exception as e:
        logger.error(f"Currency listing error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve currencies"
        )

@router.get("/{currency_code}", response_model=CurrencyResponse)
async def get_currency(currency_code: str, db: AsyncSession = Depends(get_db)):
    """Get currency by code"""
    try:
        result = await db.execute(
            select(Currency).where(Currency.code == currency_code.upper())
        )
        currency = result.scalar_one_or_none()
        
        if not currency:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Currency not found"
            )
        
        return currency
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Currency retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve currency"
        )

@router.post("/convert", response_model=CurrencyConversionResponse)
async def convert_currency(
    conversion_request: CurrencyConversionRequest,
    db: AsyncSession = Depends(get_db)
):
    """Convert amount between currencies"""
    try:
        # Get source currency
        result = await db.execute(
            select(Currency).where(Currency.code == conversion_request.from_currency)
        )
        from_currency = result.scalar_one_or_none()
        
        if not from_currency:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Source currency not found"
            )
        
        # Get target currency
        result = await db.execute(
            select(Currency).where(Currency.code == conversion_request.to_currency)
        )
        to_currency = result.scalar_one_or_none()
        
        if not to_currency:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Target currency not found"
            )
        
        # Get latest exchange rate
        result = await db.execute(
            select(ExchangeRate).where(
                ExchangeRate.from_currency == conversion_request.from_currency,
                ExchangeRate.to_currency == conversion_request.to_currency,
                ExchangeRate.valid_from <= datetime.utcnow(),
                (ExchangeRate.valid_to.is_(None) | (ExchangeRate.valid_to > datetime.utcnow()))
            ).order_by(ExchangeRate.valid_from.desc())
        )
        exchange_rate = result.scalar_one_or_none()
        
        if not exchange_rate:
            # Use base currency conversion (KES)
            if conversion_request.from_currency == "KES":
                rate = to_currency.exchange_rate
            elif conversion_request.to_currency == "KES":
                rate = 1 / from_currency.exchange_rate
            else:
                # Convert through KES
                rate = to_currency.exchange_rate / from_currency.exchange_rate
        else:
            rate = exchange_rate.rate
        
        # Calculate converted amount
        converted_amount = conversion_request.amount * rate
        
        return CurrencyConversionResponse(
            from_currency=conversion_request.from_currency,
            to_currency=conversion_request.to_currency,
            amount=conversion_request.amount,
            converted_amount=converted_amount,
            exchange_rate=rate,
            last_updated=datetime.utcnow()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Currency conversion error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Currency conversion failed"
        )

@router.get("/exchange-rates", response_model=List[ExchangeRateResponse])
async def list_exchange_rates(
    from_currency: Optional[str] = None,
    to_currency: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db)
):
    """List exchange rates"""
    try:
        query = select(ExchangeRate)
        
        if from_currency:
            query = query.where(ExchangeRate.from_currency == from_currency.upper())
        
        if to_currency:
            query = query.where(ExchangeRate.to_currency == to_currency.upper())
        
        query = query.order_by(ExchangeRate.valid_from.desc()).offset(skip).limit(limit)
        
        result = await db.execute(query)
        exchange_rates = result.scalars().all()
        
        return exchange_rates
        
    except Exception as e:
        logger.error(f"Exchange rate listing error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve exchange rates"
        )

# Admin endpoints
@admin_router.post("/exchange-rates", response_model=ExchangeRateResponse, status_code=status.HTTP_201_CREATED)
async def create_exchange_rate(
    exchange_rate_data: ExchangeRateCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create new exchange rate (admin only)"""
    if current_user.role not in [UserRole.ADMIN, UserRole.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    try:
        # Validate currencies exist
        result = await db.execute(
            select(Currency).where(Currency.code == exchange_rate_data.from_currency)
        )
        from_currency = result.scalar_one_or_none()
        
        if not from_currency:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Source currency not found"
            )
        
        result = await db.execute(
            select(Currency).where(Currency.code == exchange_rate_data.to_currency)
        )
        to_currency = result.scalar_one_or_none()
        
        if not to_currency:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Target currency not found"
            )
        
        # Create exchange rate
        new_exchange_rate = ExchangeRate(**exchange_rate_data.dict())
        
        db.add(new_exchange_rate)
        await db.commit()
        await db.refresh(new_exchange_rate)
        
        logger.info(f"Exchange rate created by {current_user.email}: {exchange_rate_data.from_currency} to {exchange_rate_data.to_currency}")
        return new_exchange_rate
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Exchange rate creation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Exchange rate creation failed"
        )

@admin_router.patch("/currencies/{currency_code}", response_model=CurrencyResponse)
async def update_currency(
    currency_code: str,
    currency_update: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update currency (admin only)"""
    if current_user.role not in [UserRole.ADMIN, UserRole.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    try:
        # Get currency
        result = await db.execute(
            select(Currency).where(Currency.code == currency_code.upper())
        )
        currency = result.scalar_one_or_none()
        
        if not currency:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Currency not found"
            )
        
        # Update currency
        allowed_fields = ["exchange_rate", "is_active", "is_default"]
        update_data = {k: v for k, v in currency_update.items() if k in allowed_fields}
        
        if update_data:
            await db.execute(
                update(Currency)
                .where(Currency.code == currency_code.upper())
                .values(**update_data)
            )
            await db.commit()
            await db.refresh(currency)
            
            logger.info(f"Currency updated by {current_user.email}: {currency_code}")
        
        return currency
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Currency update error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Currency update failed"
        )
