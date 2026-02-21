"""
Pydantic schemas for Modish Mix Store Backend
"""

# Import all schemas to make them available from app.schemas
from .user import UserCreate, UserUpdate, UserResponse, UserLogin, UserPreferencesResponse, AddressCreate, AddressUpdate, AddressResponse
from .product import ProductCreate, ProductUpdate, ProductResponse, CategoryCreate, CategoryUpdate, CategoryResponse, ProductInventoryUpdate, InventoryHistoryResponse, StockReservationResponse, ProductInventoryResponse, LowStockAlert
from .order import OrderCreate, OrderUpdate, OrderResponse, CartItemCreate, OrderItemResponse
from .payment import PaymentCreate, PaymentResponse
from .review import ReviewCreate, ReviewUpdate, ReviewResponse
from .wishlist import WishlistCreate, WishlistResponse, WishlistItemCreate, WishlistItemResponse
from .currency import CurrencyResponse, ExchangeRateCreate, ExchangeRateResponse
from .notification import NotificationCreate, NotificationResponse, NotificationTemplateCreate, NotificationTemplateResponse
from .search import SearchRequest, SearchResponse
from .coupon import CouponCreate, CouponUpdate, CouponResponse, CouponUsageResponse, CouponValidationRequest, CouponValidationResponse, CouponApplicationRequest, CouponApplicationResponse, CouponAnalytics, CouponBulkCreate, CouponBulkCreateResponse, DiscountRuleResponse
from .product_variants import (
    ProductVariantCreate, ProductVariantUpdate, ProductVariantResponse,
    VariantAttributeCreate, VariantAttributeUpdate, VariantAttributeResponse,
    VariantAttributeValueCreate, VariantAttributeValueUpdate, VariantAttributeValueResponse,
    ProductWithVariantsResponse, VariantSearchFilters, VariantAnalytics,
    VariantInventoryUpdate, VariantSelectionRequest, ProductVariantBulkCreate,
    VariantType
)
from .product_media import (
    ProductMediaCreate, ProductMediaUpdate, ProductMediaResponse,
    MediaOptimizationProfileCreate, MediaOptimizationProfileUpdate, MediaOptimizationProfileResponse,
    MediaUploadRequest, BulkMediaUploadRequest, MediaSearchFilters, MediaAnalytics,
    ThumbnailGenerationRequest, MediaProcessingRequest, MediaType, ImageFormat, MediaStatus
)

# Export all schemas
__all__ = [
    # User schemas
    "UserCreate",
    "UserUpdate", 
    "UserResponse",
    "UserLogin",
    "UserPreferencesResponse",
    "AddressCreate",
    "AddressUpdate",
    "AddressResponse",
    
    # Product schemas
    "ProductCreate",
    "ProductUpdate",
    "ProductResponse",
    "CategoryCreate",
    "CategoryUpdate",
    "CategoryResponse",
    "ProductInventoryUpdate",
    "InventoryHistoryResponse",
    "StockReservationResponse",
    "ProductInventoryResponse",
    "LowStockAlert",
    
    # Order schemas
    "OrderCreate",
    "OrderUpdate",
    "OrderResponse",
    "CartItemCreate",
    "OrderItemResponse",
    
    # Payment schemas
    "PaymentCreate",
    "PaymentResponse",
    
    # Review schemas
    "ReviewCreate",
    "ReviewUpdate",
    "ReviewResponse",
    
    # Wishlist schemas
    "WishlistCreate",
    "WishlistResponse",
    "WishlistItemCreate",
    "WishlistItemResponse",
    
    # Currency schemas
    "CurrencyResponse",
    "ExchangeRateCreate",
    "ExchangeRateResponse",
    
    # Notification schemas
    "NotificationCreate",
    "NotificationResponse",
    "NotificationTemplateCreate",
    "NotificationTemplateResponse",
    
    # Search schemas
    "SearchRequest",
    "SearchResponse",
    
    # Coupon schemas
    "CouponCreate",
    "CouponUpdate",
    "CouponResponse",
    "CouponUsageResponse",
    "CouponValidationRequest",
    "CouponValidationResponse",
    "CouponApplicationRequest",
    "CouponApplicationResponse",
    "CouponAnalytics",
    "CouponBulkCreate",
    "CouponBulkCreateResponse",
    "DiscountRuleResponse",
    
    # Product Variants schemas
    "ProductVariantCreate",
    "ProductVariantUpdate",
    "ProductVariantResponse",
    "VariantAttributeCreate",
    "VariantAttributeUpdate",
    "VariantAttributeResponse",
    "VariantAttributeValueCreate",
    "VariantAttributeValueUpdate",
    "VariantAttributeValueResponse",
    "ProductWithVariantsResponse",
    "VariantSearchFilters",
    "VariantAnalytics",
    "VariantInventoryUpdate",
    "VariantSelectionRequest",
    "ProductVariantBulkCreate",
    "VariantType",
    
    # Product Media schemas
    "ProductMediaCreate",
    "ProductMediaUpdate",
    "ProductMediaResponse",
    "MediaOptimizationProfileCreate",
    "MediaOptimizationProfileUpdate",
    "MediaOptimizationProfileResponse",
    "MediaUploadRequest",
    "BulkMediaUploadRequest",
    "MediaSearchFilters",
    "MediaAnalytics",
    "ThumbnailGenerationRequest",
    "MediaProcessingRequest",
    "MediaType",
    "ImageFormat",
    "MediaStatus"
]
