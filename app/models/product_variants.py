"""
Product Variants models for Modish Mix Store Backend
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, Numeric, Index, Enum, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
import enum

class VariantType(str, enum.Enum):
    """Variant type enumeration"""
    SIZE = "size"
    COLOR = "color"
    MATERIAL = "material"
    STYLE = "style"
    PATTERN = "pattern"
    CUSTOM = "custom"

class ProductVariant(Base):
    """Product variant model"""
    __tablename__ = "product_variants"
    
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    sku = Column(String(100), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    variant_data = Column(JSON, nullable=False)  # Store variant attributes like {"size": "L", "color": "Red"}
    
    # Pricing
    price_adjustment = Column(Numeric(12, 2), default=0.00)  # Can be positive or negative
    base_price = Column(Numeric(12, 2), nullable=False)  # Final price = product.base_price + price_adjustment
    
    # Inventory
    stock_quantity = Column(Integer, default=0)
    reserved_quantity = Column(Integer, default=0)
    low_stock_threshold = Column(Integer, default=10)
    max_stock_level = Column(Integer, default=1000)
    inventory_status = Column(Enum("app.models.product.InventoryStatus"), default="out_of_stock")
    allow_backorders = Column(Boolean, default=False)
    backorder_quantity = Column(Integer, default=0)
    
    # Status
    is_active = Column(Boolean, default=True)
    is_default = Column(Boolean, default=False)  # Default variant for the product
    
    # Metadata
    weight = Column(Numeric(8, 3))  # Weight in kg
    dimensions = Column(JSON)  # {"length": 10, "width": 5, "height": 2}
    barcode = Column(String(100), unique=True, index=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    product = relationship("Product", back_populates="variants")
    inventory_history = relationship("VariantInventoryHistory", back_populates="variant")
    stock_reservations = relationship("VariantStockReservation", back_populates="variant")
    order_items = relationship("OrderItem", back_populates="variant")
    media = relationship("ProductMedia", back_populates="variant", cascade="all, delete-orphan")

class VariantAttribute(Base):
    """Variant attribute definition model"""
    __tablename__ = "variant_attributes"
    
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    attribute_name = Column(String(100), nullable=False)  # e.g., "size", "color"
    attribute_type = Column(Enum(VariantType), nullable=False)
    is_required = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    display_name = Column(String(100), nullable=False)  # e.g., "Size", "Color"
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    product = relationship("Product", back_populates="variant_attributes")
    attribute_values = relationship("VariantAttributeValue", back_populates="attribute")

class VariantAttributeValue(Base):
    """Variant attribute value model"""
    __tablename__ = "variant_attribute_values"
    
    id = Column(Integer, primary_key=True, index=True)
    attribute_id = Column(Integer, ForeignKey("variant_attributes.id"), nullable=False)
    value = Column(String(100), nullable=False)  # e.g., "L", "Red", "Cotton"
    display_value = Column(String(100), nullable=False)  # e.g., "Large", "Red", "100% Cotton"
    sort_order = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    attribute = relationship("VariantAttribute", back_populates="attribute_values")

class VariantInventoryHistory(Base):
    """Variant inventory transaction history model"""
    __tablename__ = "variant_inventory_history"
    
    id = Column(Integer, primary_key=True, index=True)
    variant_id = Column(Integer, ForeignKey("product_variants.id"), nullable=False)
    transaction_type = Column(String(50), nullable=False)  # 'purchase', 'sale', 'adjustment', 'reservation'
    quantity_change = Column(Integer, nullable=False)  # Positive for additions, negative for reductions
    previous_quantity = Column(Integer, nullable=False)
    new_quantity = Column(Integer, nullable=False)
    reference_id = Column(String(100))  # Order ID, purchase order ID, etc.
    reference_type = Column(String(50))  # 'order', 'purchase_order', 'manual_adjustment'
    notes = Column(Text)
    created_by = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    variant = relationship("ProductVariant", back_populates="inventory_history")
    user = relationship("User")

class VariantStockReservation(Base):
    """Variant stock reservation model for pending orders"""
    __tablename__ = "variant_stock_reservations"
    
    id = Column(Integer, primary_key=True, index=True)
    variant_id = Column(Integer, ForeignKey("product_variants.id"), nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    quantity_reserved = Column(Integer, nullable=False)
    reservation_expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    variant = relationship("ProductVariant", back_populates="stock_reservations")
    order = relationship("Order")

# Create indexes for better performance
Index('idx_product_variants_product', ProductVariant.product_id)
Index('idx_product_variants_sku', ProductVariant.sku)
Index('idx_product_variants_barcode', ProductVariant.barcode)
Index('idx_variant_attributes_product', VariantAttribute.product_id)
Index('idx_variant_attribute_values_attribute', VariantAttributeValue.attribute_id)
Index('idx_variant_inventory_history_variant', VariantInventoryHistory.variant_id)
Index('idx_variant_stock_reservations_variant', VariantStockReservation.variant_id)
Index('idx_variant_stock_reservations_order', VariantStockReservation.order_id)
