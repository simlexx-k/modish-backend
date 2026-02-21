"""
Product Variants Pydantic schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from decimal import Decimal
import enum

class VariantType(str, enum.Enum):
    """Variant type enumeration"""
    SIZE = "size"
    COLOR = "color"
    MATERIAL = "material"
    STYLE = "style"
    PATTERN = "pattern"
    CUSTOM = "custom"

# Base schemas
class VariantAttributeBase(BaseModel):
    """Base variant attribute schema"""
    attribute_name: str = Field(..., max_length=100)
    attribute_type: VariantType
    is_required: bool = True
    sort_order: int = Field(0, ge=0)
    display_name: str = Field(..., max_length=100)

class VariantAttributeValueBase(BaseModel):
    """Base variant attribute value schema"""
    value: str = Field(..., max_length=100)
    display_value: str = Field(..., max_length=100)
    sort_order: int = Field(0, ge=0)
    is_active: bool = True

class ProductVariantBase(BaseModel):
    """Base product variant schema"""
    name: str = Field(..., max_length=255)
    variant_data: Dict[str, Any] = Field(..., description="Variant attributes like {'size': 'L', 'color': 'Red'}")
    price_adjustment: Decimal = Field(0.00, description="Price adjustment from base product price")
    base_price: Decimal = Field(..., ge=0)
    
    # Inventory
    stock_quantity: int = Field(0, ge=0)
    low_stock_threshold: int = Field(10, ge=0)
    max_stock_level: int = Field(1000, ge=0)
    allow_backorders: bool = False
    backorder_quantity: int = Field(0, ge=0)
    
    # Status
    is_active: bool = True
    is_default: bool = False
    
    # Metadata
    weight: Optional[Decimal] = Field(None, ge=0, description="Weight in kg")
    dimensions: Optional[Dict[str, Any]] = Field(None, description="Dimensions like {'length': 10, 'width': 5, 'height': 2}")
    barcode: Optional[str] = Field(None, max_length=100)

    @validator('variant_data')
    def validate_variant_data(cls, v):
        if not isinstance(v, dict) or not v:
            raise ValueError('variant_data must be a non-empty dictionary')
        return v

# Create schemas
class VariantAttributeCreate(VariantAttributeBase):
    """Variant attribute creation schema"""
    pass

class VariantAttributeValueCreate(VariantAttributeValueBase):
    """Variant attribute value creation schema"""
    pass

class ProductVariantCreate(ProductVariantBase):
    """Product variant creation schema"""
    sku: str = Field(..., max_length=100, pattern=r'^[A-Z0-9_-]+$')

class VariantAttributeBulkCreate(BaseModel):
    """Bulk create variant attributes schema"""
    attributes: List[VariantAttributeCreate]
    values: Dict[str, List[VariantAttributeValueCreate]]  # attribute_name -> list of values

class ProductVariantBulkCreate(BaseModel):
    """Bulk create product variants schema"""
    variants: List[ProductVariantCreate]

# Update schemas
class VariantAttributeUpdate(BaseModel):
    """Variant attribute update schema"""
    attribute_name: Optional[str] = Field(None, max_length=100)
    attribute_type: Optional[VariantType] = None
    is_required: Optional[bool] = None
    sort_order: Optional[int] = Field(None, ge=0)
    display_name: Optional[str] = Field(None, max_length=100)

class VariantAttributeValueUpdate(BaseModel):
    """Variant attribute value update schema"""
    value: Optional[str] = Field(None, max_length=100)
    display_value: Optional[str] = Field(None, max_length=100)
    sort_order: Optional[int] = Field(None, ge=0)
    is_active: Optional[bool] = None

class ProductVariantUpdate(BaseModel):
    """Product variant update schema"""
    name: Optional[str] = Field(None, max_length=255)
    variant_data: Optional[Dict[str, Any]] = None
    price_adjustment: Optional[Decimal] = None
    base_price: Optional[Decimal] = Field(None, ge=0)
    stock_quantity: Optional[int] = Field(None, ge=0)
    low_stock_threshold: Optional[int] = Field(None, ge=0)
    max_stock_level: Optional[int] = Field(None, ge=0)
    allow_backorders: Optional[bool] = None
    backorder_quantity: Optional[int] = Field(None, ge=0)
    is_active: Optional[bool] = None
    is_default: Optional[bool] = None
    weight: Optional[Decimal] = Field(None, ge=0)
    dimensions: Optional[Dict[str, Any]] = None
    barcode: Optional[str] = Field(None, max_length=100)

# Response schemas
class VariantAttributeValueResponse(VariantAttributeValueBase):
    """Variant attribute value response schema"""
    id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class VariantAttributeResponse(VariantAttributeBase):
    """Variant attribute response schema"""
    id: int
    product_id: int
    created_at: datetime
    updated_at: datetime
    attribute_values: List[VariantAttributeValueResponse] = []
    
    class Config:
        from_attributes = True

class ProductVariantResponse(ProductVariantBase):
    """Product variant response schema"""
    id: int
    product_id: int
    sku: str
    inventory_status: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

# Product with variants response
class ProductWithVariantsResponse(BaseModel):
    """Product response with variants"""
    id: int
    sku: str
    name: str
    slug: str
    description: Optional[str]
    price: Decimal
    currency: str
    status: str
    category_id: Optional[int]
    brand: Optional[str]
    is_active: bool
    stock_quantity: int
    inventory_status: str
    created_at: datetime
    updated_at: datetime
    
    # Variants
    variants: List[ProductVariantResponse] = []
    variant_attributes: List[VariantAttributeResponse] = []
    
    class Config:
        from_attributes = True

# Variant selection schemas
class VariantSelectionRequest(BaseModel):
    """Variant selection request schema"""
    variant_id: int
    quantity: int = Field(1, ge=1)

class VariantInventoryUpdate(BaseModel):
    """Schema for updating variant inventory"""
    stock_quantity: Optional[int] = None
    low_stock_threshold: Optional[int] = None
    max_stock_level: Optional[int] = None
    allow_backorders: Optional[bool] = None
    backorder_quantity: Optional[int] = None

# Search and filter schemas
class VariantSearchFilters(BaseModel):
    """Variant search filters schema"""
    product_id: Optional[int] = None
    sku: Optional[str] = None
    name: Optional[str] = None
    is_active: Optional[bool] = None
    inventory_status: Optional[str] = None
    min_price: Optional[Decimal] = None
    max_price: Optional[Decimal] = None
    in_stock: Optional[bool] = None

# Analytics schemas
class VariantAnalytics(BaseModel):
    """Variant analytics schema"""
    total_variants: int
    active_variants: int
    variants_in_stock: int
    variants_low_stock: int
    variants_out_of_stock: int
    total_stock_value: Decimal
    average_price: Decimal
    top_selling_variants: List[Dict[str, Any]]

class VariantInventoryAnalytics(BaseModel):
    """Variant inventory analytics schema"""
    variant_id: int
    variant_name: str
    current_stock: int
    reserved_stock: int
    available_stock: int
    stock_value: Decimal
    days_of_inventory: Optional[int]
    reorder_point: int
