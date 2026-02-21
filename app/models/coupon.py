"""
Coupon and discount models for Modish Mix Store Backend
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, Numeric, Enum, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
import enum

class DiscountType(str, enum.Enum):
    """Discount type enumeration"""
    PERCENTAGE = "percentage"  # Percentage discount
    FIXED_AMOUNT = "fixed_amount"  # Fixed amount discount
    FREE_SHIPPING = "free_shipping"  # Free shipping
    BUY_X_GET_Y = "buy_x_get_y"  # Buy X get Y free

class CouponStatus(str, enum.Enum):
    """Coupon status enumeration"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    EXPIRED = "expired"
    DEPLETED = "depleted"

class Coupon(Base):
    """Coupon model for discounts"""
    __tablename__ = "coupons"
    
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    
    # Discount configuration
    discount_type = Column(Enum(DiscountType), nullable=False)
    discount_value = Column(Numeric(10, 2), nullable=False)  # Percentage or fixed amount
    minimum_order_amount = Column(Numeric(12, 2), default=0)  # Minimum order value to apply
    maximum_discount_amount = Column(Numeric(12, 2), nullable=True)  # Cap on discount for percentage
    
    # Usage limits
    max_usage_count = Column(Integer, nullable=True)  # Total usage limit
    max_usage_per_user = Column(Integer, default=1)  # Per user usage limit
    current_usage_count = Column(Integer, default=0)  # Current total usage
    
    # Validity
    valid_from = Column(DateTime(timezone=True), nullable=False)
    valid_until = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True)
    
    # Applicability
    applicable_products = Column(Text, nullable=True)  # JSON array of product IDs
    applicable_categories = Column(Text, nullable=True)  # JSON array of category IDs
    applicable_user_types = Column(Text, nullable=True)  # JSON array of user types
    first_time_user_only = Column(Boolean, default=False)  # Only for new users
    
    # Audit fields
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User")
    coupon_usages = relationship("CouponUsage", back_populates="coupon")

class CouponUsage(Base):
    """Coupon usage tracking"""
    __tablename__ = "coupon_usages"
    
    id = Column(Integer, primary_key=True, index=True)
    coupon_id = Column(Integer, ForeignKey("coupons.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    
    # Usage details
    discount_amount = Column(Numeric(12, 2), nullable=False)  # Actual discount applied
    order_amount = Column(Numeric(12, 2), nullable=False)  # Order amount before discount
    order_amount_after_discount = Column(Numeric(12, 2), nullable=False)  # Order amount after discount
    
    # Metadata
    used_at = Column(DateTime(timezone=True), server_default=func.now())
    ip_address = Column(String(45), nullable=True)  # User's IP address
    user_agent = Column(Text, nullable=True)  # User's browser/device info
    
    # Relationships
    coupon = relationship("Coupon", back_populates="coupon_usages")
    user = relationship("User")
    order = relationship("Order")

class DiscountRule(Base):
    """Advanced discount rules and conditions"""
    __tablename__ = "discount_rules"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    
    # Rule configuration
    rule_type = Column(String(100), nullable=False)  # 'bulk_discount', 'seasonal', 'loyalty', etc.
    conditions = Column(Text, nullable=False)  # JSON configuration for rule conditions
    discount_config = Column(Text, nullable=False)  # JSON configuration for discount application
    
    # Priority and precedence
    priority = Column(Integer, default=1)  # Higher number = higher priority
    is_active = Column(Boolean, default=True)
    
    # Validity
    valid_from = Column(DateTime(timezone=True), nullable=False)
    valid_until = Column(DateTime(timezone=True), nullable=True)
    
    # Audit fields
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User")

# Create indexes for better performance
Index('idx_coupons_code', Coupon.code)
Index('idx_coupons_status', Coupon.is_active, Coupon.valid_from, Coupon.valid_until)
Index('idx_coupons_type', Coupon.discount_type)
Index('idx_coupon_usages_coupon', CouponUsage.coupon_id)
Index('idx_coupon_usages_user', CouponUsage.user_id)
Index('idx_coupon_usages_order', CouponUsage.order_id)
Index('idx_discount_rules_type', DiscountRule.rule_type)
Index('idx_discount_rules_active', DiscountRule.is_active, DiscountRule.valid_from, DiscountRule.valid_until)
Index('idx_discount_rules_priority', DiscountRule.priority)
