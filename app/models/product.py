"""
Product-related models for Modish Mix Store Backend
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, Numeric, Index, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
import enum

class InventoryStatus(enum.Enum):
    """Inventory status enumeration"""
    IN_STOCK = "in_stock"
    LOW_STOCK = "low_stock"
    OUT_OF_STOCK = "out_of_stock"
    DISCONTINUED = "discontinued"

class Category(Base):
    """Product category model"""
    __tablename__ = "categories"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(255), unique=True, index=True, nullable=False)
    description = Column(Text)
    parent_id = Column(Integer, ForeignKey("categories.id"))
    is_active = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    parent = relationship("Category", remote_side=[id], backref="children")
    products = relationship("Product", back_populates="category")

class Product(Base):
    """Product model"""
    __tablename__ = "products"
    
    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(100), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    slug = Column(String(255), unique=True, index=True, nullable=False)
    description = Column(Text)
    price = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), ForeignKey("currencies.code"), default="KES", nullable=False)
    status = Column(String(50), default="active")
    category_id = Column(Integer, ForeignKey("categories.id"))
    brand = Column(String(100))
    is_active = Column(Boolean, default=True)
    is_featured = Column(Boolean, default=False)
    
    # Inventory fields
    stock_quantity = Column(Integer, default=0)
    reserved_quantity = Column(Integer, default=0)
    low_stock_threshold = Column(Integer, default=10)
    max_stock_level = Column(Integer, default=1000)
    inventory_status = Column(Enum(InventoryStatus), default=InventoryStatus.OUT_OF_STOCK)
    allow_backorders = Column(Boolean, default=False)
    backorder_quantity = Column(Integer, default=0)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    category = relationship("Category", back_populates="products")
    currency_info = relationship("Currency", foreign_keys=[currency])
    order_items = relationship("OrderItem", back_populates="product")
    reviews = relationship("Review", back_populates="product")
    inventory_history = relationship("InventoryHistory", back_populates="product")
    stock_reservations = relationship("StockReservation", back_populates="product")
    variants = relationship("ProductVariant", back_populates="product", cascade="all, delete-orphan")
    variant_attributes = relationship("VariantAttribute", back_populates="product", cascade="all, delete-orphan")
    media = relationship("ProductMedia", back_populates="product", cascade="all, delete-orphan")

class InventoryHistory(Base):
    """Inventory transaction history model"""
    __tablename__ = "inventory_history"
    
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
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
    product = relationship("Product", back_populates="inventory_history")
    user = relationship("User")

class StockReservation(Base):
    """Stock reservation model for pending orders"""
    __tablename__ = "stock_reservations"
    
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    quantity_reserved = Column(Integer, nullable=False)
    reservation_expires_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(50), default="active")  # 'active', 'fulfilled', 'expired', 'cancelled'
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    product = relationship("Product", back_populates="stock_reservations")
    order = relationship("Order")

# Create indexes for better performance (moved to end after all classes defined)
Index('idx_products_category', Product.category_id)
Index('idx_products_status', Product.status)
Index('idx_products_featured', Product.is_featured)
Index('idx_products_search', Product.name, Product.description, postgresql_using='gin')
Index('idx_products_inventory', Product.inventory_status, Product.stock_quantity)
Index('idx_inventory_history_product', InventoryHistory.product_id)
Index('idx_inventory_history_type', InventoryHistory.transaction_type)
Index('idx_stock_reservations_product', StockReservation.product_id)
Index('idx_stock_reservations_order', StockReservation.order_id)
Index('idx_stock_reservations_status', StockReservation.status)
