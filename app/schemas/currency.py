"""
Currency-related Pydantic schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from decimal import Decimal

# Base schemas
class CurrencyBase(BaseModel):
    """Base currency schema"""
    code: str = Field(..., max_length=3)
    name: str = Field(..., max_length=255)
    symbol: str = Field(..., max_length=10)
    exchange_rate: Decimal = Field(..., ge=0)

class ExchangeRateBase(BaseModel):
    """Base exchange rate schema"""
    from_currency: str = Field(..., max_length=3)
    to_currency: str = Field(..., max_length=3)
    rate: Decimal = Field(..., ge=0)
    source: str = Field(..., max_length=100)
    valid_from: datetime
    valid_to: Optional[datetime] = None

# Create schemas
class ExchangeRateCreate(ExchangeRateBase):
    """Exchange rate creation schema"""
    pass

# Response schemas
class CurrencyResponse(CurrencyBase):
    """Currency response schema"""
    id: int
    is_active: bool
    is_default: bool
    last_updated: datetime
    
    class Config:
        from_attributes = True

class ExchangeRateResponse(ExchangeRateBase):
    """Exchange rate response schema"""
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Conversion schemas
class CurrencyConversionRequest(BaseModel):
    """Currency conversion request schema"""
    from_currency: str = Field(..., max_length=3)
    to_currency: str = Field(..., max_length=3)
    amount: Decimal = Field(..., ge=0)

class CurrencyConversionResponse(BaseModel):
    """Currency conversion response schema"""
    from_currency: str
    to_currency: str
    amount: Decimal
    converted_amount: Decimal
    exchange_rate: Decimal
    last_updated: datetime
