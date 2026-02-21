"""
SQLAlchemy models for Modish Mix Store Backend
"""

# Import all models to make them available from app.models
from .user import User
from .product import Product, Category, InventoryHistory, StockReservation, InventoryStatus
from .order import Order, OrderItem
from .payment import Payment, PaymentStatus, PaymentProvider
from .review import Review
from .wishlist import Wishlist, WishlistItem
from .currency import Currency
from .notification import Notification, NotificationTemplate
from .tax import TaxRate, TaxCalculation, VATReturn, VATTransaction, TaxCertificate, TaxExemption, TaxType, TaxStatus
from .coupon import Coupon, CouponUsage, DiscountRule, DiscountType, CouponStatus
from .product_variants import (
    ProductVariant, VariantAttribute, VariantAttributeValue,
    VariantInventoryHistory, VariantStockReservation, VariantType
)
from .product_media import (
    ProductMedia, MediaProcessingJob, MediaOptimizationProfile, MediaUsage,
    MediaType, ImageFormat, MediaStatus
)
from .tenant import Tenant, TenantConfiguration, TenantUser, TenantStatus, TenantPlan

# Export all models
__all__ = [
    # User models
    "User",
    
    # Product models
    "Product",
    "Category",
    "InventoryHistory",
    "StockReservation",
    "InventoryStatus",
    
    # Order models
    "Order",
    "OrderItem",
    
    # Payment models
    "Payment",
    "PaymentStatus",
    "PaymentProvider",
    
    # Review models
    "Review",
    
    # Wishlist models
    "Wishlist",
    "WishlistItem",
    
    # Currency models
    "Currency",
    
    # Notification models
    "Notification",
    "NotificationTemplate",
    
    # Tax models
    "TaxRate",
    "TaxCalculation",
    "VATReturn",
    "VATTransaction",
    "TaxCertificate",
    "TaxExemption",
    "TaxType",
    "TaxStatus",
    
    # Coupon models
    "Coupon",
    "CouponUsage",
    "DiscountRule",
    "DiscountType",
    "CouponStatus",
    
    # Product Variants models
    "ProductVariant",
    "VariantAttribute",
    "VariantAttributeValue",
    "VariantInventoryHistory",
    "VariantStockReservation",
    "VariantType",
    
    # Product Media models
    "ProductMedia",
    "MediaProcessingJob",
    "MediaOptimizationProfile",
    "MediaUsage",
    "MediaType",
    "ImageFormat",
    "MediaStatus",
    
    # Tenant models
    "Tenant",
    "TenantConfiguration",
    "TenantUser",
    "TenantStatus",
    "TenantPlan"
]
