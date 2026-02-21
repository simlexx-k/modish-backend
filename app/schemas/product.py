"""
Product-related Pydantic schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
import enum
from typing import List, Optional

# Base schemas
class CategoryBase(BaseModel):
    """Base category schema"""
    name: str = Field(..., max_length=255)
    slug: str = Field(..., max_length=255)
    description: Optional[str] = None
    parent_id: Optional[int] = None
    sort_order: int = Field(0, ge=0)

class ProductBase(BaseModel):
    """Base product schema"""
    sku: str = Field(..., max_length=100)
    name: str = Field(..., max_length=255)
    slug: str = Field(..., max_length=255)
    description: Optional[str] = None
    price: Decimal = Field(..., ge=0)
    currency: str = Field("KES", max_length=3)
    category_id: Optional[int] = None
    brand: Optional[str] = Field(None, max_length=100)
    is_featured: bool = False

# Create schemas
class CategoryCreate(CategoryBase):
    """Category creation schema"""
    pass

class ProductCreate(ProductBase):
    """Product creation schema"""
    pass

# Update schemas
class CategoryUpdate(BaseModel):
    """Category update schema"""
    name: Optional[str] = Field(None, max_length=255)
    slug: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    parent_id: Optional[int] = None
    sort_order: Optional[int] = Field(None, ge=0)
    is_active: Optional[bool] = None

class ProductUpdate(BaseModel):
    """Product update schema"""
    sku: Optional[str] = Field(None, max_length=100)
    name: Optional[str] = Field(None, max_length=255)
    slug: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    price: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[str] = Field(None, max_length=3)
    category_id: Optional[int] = None
    brand: Optional[str] = Field(None, max_length=100)
    status: Optional[str] = Field(None, max_length=50)
    is_active: Optional[bool] = None
    is_featured: Optional[bool] = None

# Response schemas
class CategoryResponse(CategoryBase):
    """Category response schema"""
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    children: List['CategoryResponse'] = []
    
    class Config:
        from_attributes = True

class CategoryBrief(BaseModel):
    """Lightweight category schema for embedding"""
    id: int
    name: str
    slug: str
    
    class Config:
        from_attributes = True

class CategoryDetail(BaseModel):
    """Category detail for page header"""
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    
    class Config:
        from_attributes = True

class ProductResponse(ProductBase):
    """Product response schema"""
    id: int
    status: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    category: Optional[CategoryBrief] = None
    is_featured: Optional[bool] = None
    average_rating: Optional[float] = None
    reviews_count: Optional[int] = None
    
    class Config:
        from_attributes = True


class ProductListResponse(BaseModel):
    """Paginated list response for products with additional metadata"""
    items: List[ProductResponse]
    total: int
    skip: int
    limit: int
    available_brands: Optional[List[str]] = None

# Update forward references
CategoryResponse.model_rebuild()

class InventoryStatus(str, enum.Enum):
    """Inventory status enumeration"""
    IN_STOCK = "in_stock"
    LOW_STOCK = "low_stock"
    OUT_OF_STOCK = "out_of_stock"
    DISCONTINUED = "discontinued"

class ProductInventoryUpdate(BaseModel):
    """Schema for updating product inventory"""
    stock_quantity: Optional[int] = None
    low_stock_threshold: Optional[int] = None
    max_stock_level: Optional[int] = None
    allow_backorders: Optional[bool] = None
    notes: Optional[str] = None

class InventoryHistoryResponse(BaseModel):
    """Schema for inventory history response"""
    id: int
    product_id: int
    transaction_type: str
    quantity_change: int
    previous_quantity: int
    new_quantity: int
    reference_id: Optional[str] = None
    reference_type: Optional[str] = None
    notes: Optional[str] = None
    created_by: Optional[int] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

class StockReservationResponse(BaseModel):
    """Schema for stock reservation response"""
    id: int
    product_id: int
    order_id: int
    quantity_reserved: int
    reservation_expires_at: datetime
    status: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class ProductInventoryResponse(BaseModel):
    """Schema for product inventory response"""
    product_id: int
    sku: str
    name: str
    stock_quantity: int
    reserved_quantity: int
    available_quantity: int
    low_stock_threshold: int
    max_stock_level: int
    inventory_status: InventoryStatus
    allow_backorders: bool
    backorder_quantity: int
    last_updated: datetime
    
    class Config:
        from_attributes = True

class LowStockAlert(BaseModel):
    """Schema for low stock alert"""
    product_id: int
    sku: str
    name: str
    current_stock: int
    threshold: int
    days_until_out_of_stock: Optional[int] = None
    alert_level: str  # 'warning', 'critical', 'urgent'
    
    class Config:
        from_attributes = True
