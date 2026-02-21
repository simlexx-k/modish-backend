"""
Payment-related Pydantic schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from decimal import Decimal
from app.models.payment import PaymentStatus, PaymentProvider

# Base schemas
class PaymentBase(BaseModel):
    """Base payment schema"""
    order_id: int
    amount: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[str] = Field(None, max_length=3)
    exchange_rate: Optional[Decimal] = Field(None, ge=0)
    reference: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None

# Create schemas
class PaymentCreate(PaymentBase):
    """Payment creation schema"""
    phone_number: Optional[str] = Field(None, max_length=20)

# Update schemas
class PaymentStatusUpdate(BaseModel):
    """Payment status update schema"""
    status: PaymentStatus
    transaction_id: Optional[str] = Field(None, max_length=255)
    metadata: Optional[str] = None

# Response schemas
class PaymentResponse(PaymentBase):
    """Payment response schema"""
    amount: Decimal
    currency: str
    exchange_rate: Decimal
    id: int
    provider: PaymentProvider
    status: PaymentStatus
    transaction_id: Optional[str] = None
    mpesa_transaction_id: Optional[str] = None
    phone_number: Optional[str] = None
    payment_metadata: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

# Webhook schemas
class MpesaWebhook(BaseModel):
    """M-Pesa webhook schema"""
    transaction_id: str
    status: str
    amount: Decimal
    phone_number: str
    reference: Optional[str] = None
    timestamp: datetime

class StripeWebhook(BaseModel):
    """Stripe webhook schema"""
    payment_intent_id: str
    status: str
    amount: int  # Amount in cents
    currency: str
    metadata: Optional[dict] = None
