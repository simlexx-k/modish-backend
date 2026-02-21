"""
Order-related models for Modish Mix Store Backend
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, Numeric, Enum, Index, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
import enum

class OrderStatus(str, enum.Enum):
    """Order status enumeration"""
    DRAFT = "draft"
    PENDING_PAYMENT = "pending_payment"
    PAID = "paid"
    FULFILLING = "fulfilling"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"

class DeliveryMethod(str, enum.Enum):
    """Delivery method enumeration"""
    LOCAL_PICKUP = "local_pickup"
    COURIER = "courier"
    SELF_DELIVERY = "self_delivery"

class Order(Base):
    """Order model"""
    __tablename__ = "orders"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    order_number = Column(String(50), unique=True, index=True, nullable=False)
    status = Column(
        Enum(
            OrderStatus,
            name="order_status",
            create_type=False,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        default=OrderStatus.DRAFT.value,
    )
    total_amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), ForeignKey("currencies.code"), default="KES", nullable=False)
    exchange_rate_applied = Column(Numeric(10, 6), default=1.0)
    delivery_method = Column(
        Enum(
            DeliveryMethod,
            name="delivery_method",
            create_type=False,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        )
    )
    pickup_location_id = Column(Integer, ForeignKey("addresses.id"))
    delivery_address_id = Column(Integer, ForeignKey("addresses.id"))
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="orders")
    currency_info = relationship("Currency", foreign_keys=[currency])
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    delivery_address = relationship("Address", foreign_keys=[delivery_address_id])
    pickup_location = relationship("Address", foreign_keys=[pickup_location_id])
    payments = relationship("Payment", back_populates="order")
    tax_calculations = relationship("TaxCalculation", back_populates="order")

class OrderItem(Base):
    """Order item model"""
    __tablename__ = "order_items"
    
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    variant_id = Column(Integer, ForeignKey("product_variants.id"))  # Optional: for products with variants
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(12, 2), nullable=False)
    currency_at_time = Column(String(3), ForeignKey("currencies.code"), default="KES")
    total_price = Column(Numeric(12, 2), nullable=False)
    variant_data = Column(JSON)  # Store variant info at time of order
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    order = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")
    variant = relationship("ProductVariant", back_populates="order_items")
    currency_info = relationship("Currency", foreign_keys=[currency_at_time])

# Create indexes for better performance
Index('idx_orders_user', Order.user_id)
Index('idx_orders_status', Order.status)
Index('idx_orders_delivery_method', Order.delivery_method)
Index('idx_order_items_order', OrderItem.order_id)
Index('idx_order_items_product', OrderItem.product_id)
