"""
Order-related Pydantic schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from decimal import Decimal
from app.models.order import OrderStatus, DeliveryMethod

# Base schemas
class OrderItemBase(BaseModel):
    """Base order item schema"""
    product_id: int
    quantity: int = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    total_price: Decimal = Field(..., ge=0)
    variant_id: Optional[int] = None
    variant_name: Optional[str] = None
    variant_data: Optional[Dict[str, Any]] = None
    product_name: Optional[str] = None
    product_slug: Optional[str] = None
    product_brand: Optional[str] = None
    product_thumbnail: Optional[str] = None

class OrderBase(BaseModel):
    """Base order schema"""
    delivery_method: Optional[DeliveryMethod] = None
    pickup_location_id: Optional[int] = None
    delivery_address_id: Optional[int] = None
    notes: Optional[str] = None

# Create schemas
class CartItemCreate(BaseModel):
    """Cart item creation schema"""
    product_id: int
    quantity: int = Field(..., gt=0)
    variant_id: Optional[int] = None

class CartItemUpdate(BaseModel):
    """Cart item update schema"""
    quantity: int = Field(..., gt=0)

class OrderCreate(BaseModel):
    """Order creation schema"""
    delivery_method: DeliveryMethod
    pickup_location_id: Optional[int] = None
    delivery_address_id: Optional[int] = None
    notes: Optional[str] = None

# Response schemas
class CartItemResponse(OrderItemBase):
    """Cart item response schema"""
    id: int
    order_id: int
    currency_at_time: str
    created_at: datetime
    
    class Config:
        from_attributes = True

class CartResponse(BaseModel):
    """Cart response schema"""
    id: int
    order_number: str
    total_amount: Decimal
    currency: str
    items: List[CartItemResponse] = []
    
    class Config:
        from_attributes = True

class OrderItemResponse(OrderItemBase):
    """Order item response schema"""
    id: int
    order_id: int
    currency_at_time: str
    created_at: datetime
    
    class Config:
        from_attributes = True

class OrderResponse(OrderBase):
    """Order response schema"""
    id: int
    user_id: int
    order_number: str
    status: OrderStatus
    total_amount: Decimal
    currency: str
    exchange_rate_applied: Decimal
    items: List[OrderItemResponse] = []
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

# Update schemas
class OrderUpdate(BaseModel):
    """Order update schema"""
    status: Optional[OrderStatus] = None
    notes: Optional[str] = None

# Checkout schemas
class CheckoutRequest(BaseModel):
    """Checkout request schema"""
    delivery_method: DeliveryMethod
    pickup_location_id: Optional[int] = None
    delivery_address_id: Optional[int] = None
    notes: Optional[str] = None
    currency: str = Field("KES", max_length=3)

class CheckoutResponse(BaseModel):
    """Checkout response schema"""
    order: OrderResponse
    payment_url: Optional[str] = None
    message: str


class OrderActionRequest(BaseModel):
    """Request body for order actions like cancel/refund."""
    reason: Optional[str] = Field(None, max_length=500)


class OrderActionResponse(BaseModel):
    """Response for order lifecycle actions."""
    order: OrderResponse
    action: str
    message: str
