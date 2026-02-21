"""
Coupon and discount schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from decimal import Decimal
import enum

class DiscountType(str, enum.Enum):
    """Discount type enumeration"""
    PERCENTAGE = "percentage"
    FIXED_AMOUNT = "fixed_amount"
    FREE_SHIPPING = "free_shipping"
    BUY_X_GET_Y = "buy_x_get_y"

class CouponStatus(str, enum.Enum):
    """Coupon status enumeration"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    EXPIRED = "expired"
    DEPLETED = "depleted"

# Base schemas
class CouponBase(BaseModel):
    """Base coupon schema"""
    name: str = Field(..., max_length=255)
    description: Optional[str] = None
    discount_type: DiscountType
    discount_value: Decimal = Field(..., ge=0)
    minimum_order_amount: Decimal = Field(0, ge=0)
    maximum_discount_amount: Optional[Decimal] = Field(None, ge=0)
    max_usage_count: Optional[int] = Field(None, ge=1)
    max_usage_per_user: int = Field(1, ge=1)
    valid_from: datetime
    valid_until: Optional[datetime] = None
    applicable_products: Optional[List[int]] = None
    applicable_categories: Optional[List[int]] = None
    applicable_user_types: Optional[List[str]] = None
    first_time_user_only: bool = False

# Create schemas
class CouponCreate(CouponBase):
    """Coupon creation schema"""
    code: str = Field(..., max_length=50, pattern=r'^[A-Z0-9_-]+$')

class CouponUpdate(BaseModel):
    """Coupon update schema"""
    name: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    discount_type: Optional[DiscountType] = None
    discount_value: Optional[Decimal] = Field(None, ge=0)
    minimum_order_amount: Optional[Decimal] = Field(None, ge=0)
    maximum_discount_amount: Optional[Decimal] = Field(None, ge=0)
    max_usage_count: Optional[int] = Field(None, ge=1)
    max_usage_per_user: Optional[int] = Field(None, ge=1)
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    applicable_products: Optional[List[int]] = None
    applicable_categories: Optional[List[int]] = None
    applicable_user_types: Optional[List[str]] = None
    first_time_user_only: Optional[bool] = None
    is_active: Optional[bool] = None

# Response schemas
class CouponResponse(CouponBase):
    """Coupon response schema"""
    id: int
    code: str
    current_usage_count: int
    is_active: bool
    status: CouponStatus
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class CouponUsageResponse(BaseModel):
    """Coupon usage response schema"""
    id: int
    coupon_id: int
    user_id: int
    order_id: int
    discount_amount: Decimal
    order_amount: Decimal
    order_amount_after_discount: Decimal
    used_at: datetime
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    
    class Config:
        from_attributes = True

class DiscountRuleResponse(BaseModel):
    """Discount rule response schema"""
    id: int
    name: str
    description: Optional[str]
    rule_type: str
    conditions: Dict[str, Any]
    discount_config: Dict[str, Any]
    priority: int
    is_active: bool
    valid_from: datetime
    valid_until: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

# Validation schemas
class CouponValidationRequest(BaseModel):
    """Coupon validation request schema"""
    code: str = Field(..., max_length=50)
    order_amount: Decimal = Field(..., ge=0)
    user_id: Optional[int] = None
    product_ids: Optional[List[int]] = None
    category_ids: Optional[List[int]] = None

class CouponValidationResponse(BaseModel):
    """Coupon validation response schema"""
    is_valid: bool
    coupon: Optional[CouponResponse] = None
    discount_amount: Optional[Decimal] = None
    order_amount_after_discount: Optional[Decimal] = None
    error_message: Optional[str] = None
    warnings: List[str] = []

class CouponApplicationRequest(BaseModel):
    """Coupon application request schema"""
    coupon_id: int
    order_id: int
    user_id: int
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None

class CouponApplicationResponse(BaseModel):
    """Coupon application response schema"""
    success: bool
    coupon_usage: Optional[CouponUsageResponse] = None
    discount_amount: Optional[Decimal] = None
    order_amount_after_discount: Optional[Decimal] = None
    error_message: Optional[str] = None

# Analytics schemas
class CouponAnalytics(BaseModel):
    """Coupon analytics schema"""
    total_coupons: int
    active_coupons: int
    expired_coupons: int
    total_usage: int
    total_discount_given: Decimal
    average_discount_per_usage: Decimal
    most_popular_coupon: Optional[str] = None
    usage_by_type: Dict[str, int]
    revenue_impact: Decimal

class CouponUsageAnalytics(BaseModel):
    """Coupon usage analytics schema"""
    coupon_id: int
    coupon_code: str
    coupon_name: str
    total_usage: int
    unique_users: int
    total_discount_given: Decimal
    average_order_value: Decimal
    conversion_rate: float
    usage_trend: List[Dict[str, Any]]

# Admin schemas
class CouponBulkCreate(BaseModel):
    """Bulk coupon creation schema"""
    prefix: str = Field(..., max_length=20)
    count: int = Field(..., ge=1, le=1000)
    coupon_data: CouponBase

class CouponBulkCreateResponse(BaseModel):
    """Bulk coupon creation response schema"""
    success: bool
    created_count: int
    coupons: List[CouponResponse]
    errors: List[str] = []

# Utility schemas
class DiscountCalculation(BaseModel):
    """Discount calculation schema"""
    original_amount: Decimal
    discount_type: DiscountType
    discount_value: Decimal
    calculated_discount: Decimal
    final_amount: Decimal
    savings_percentage: float

class CouponSearchFilters(BaseModel):
    """Coupon search filters schema"""
    status: Optional[CouponStatus] = None
    discount_type: Optional[DiscountType] = None
    is_active: Optional[bool] = None
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    min_discount_value: Optional[Decimal] = None
    max_discount_value: Optional[Decimal] = None
    search_term: Optional[str] = None
