"""
Wishlist-related Pydantic schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from decimal import Decimal

# Base schemas
class WishlistBase(BaseModel):
    """Base wishlist schema"""
    name: str = Field(..., min_length=1, max_length=100, description="Wishlist name")
    description: Optional[str] = Field(None, description="Wishlist description")
    is_public: bool = Field(False, description="Whether the wishlist is public")

class WishlistItemBase(BaseModel):
    """Base wishlist item schema"""
    notes: Optional[str] = Field(None, description="User notes about the item")
    priority: str = Field("medium", description="Item priority (low, medium, high)")

# Create schemas
class WishlistCreate(WishlistBase):
    """Wishlist creation schema"""
    pass

class WishlistItemCreate(BaseModel):
    """Wishlist item creation schema"""
    product_id: int = Field(..., description="Product ID to add to wishlist")
    notes: Optional[str] = Field(None, description="User notes about the item")
    priority: str = Field("medium", description="Item priority (low, medium, high)")

# Update schemas
class WishlistUpdate(BaseModel):
    """Wishlist update schema"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    is_public: Optional[bool] = None

class WishlistItemUpdate(BaseModel):
    """Wishlist item update schema"""
    notes: Optional[str] = None
    priority: Optional[str] = Field(None, description="Item priority (low, medium, high)")

# Response schemas
class WishlistItemResponse(BaseModel):
    """Wishlist item response schema"""
    id: int
    product_id: int
    added_at: datetime
    notes: Optional[str] = None
    priority: str
    is_available: bool
    
    # Product information
    product_name: str
    product_slug: str
    product_price: Decimal
    product_currency: str
    product_image: Optional[str] = None
    
    class Config:
        from_attributes = True

class WishlistResponse(WishlistBase):
    """Wishlist response schema"""
    id: int
    user_id: int
    is_default: bool
    created_at: datetime
    updated_at: datetime
    item_count: int = 0
    
    class Config:
        from_attributes = True

class WishlistDetailResponse(WishlistResponse):
    """Detailed wishlist response with items"""
    items: List[WishlistItemResponse] = []

# List responses
class WishlistListResponse(BaseModel):
    """Paginated wishlist list response"""
    wishlists: List[WishlistResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

class WishlistItemListResponse(BaseModel):
    """Paginated wishlist item list response"""
    items: List[WishlistItemResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

# Analytics schemas
class WishlistAnalytics(BaseModel):
    """Wishlist analytics for admin dashboard"""
    total_wishlists: int
    total_wishlist_items: int
    average_items_per_wishlist: float
    most_wished_products: List[dict]
    wishlist_creation_trend: List[dict]
    public_wishlists_count: int
    private_wishlists_count: int
