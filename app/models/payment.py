"""
Payment model for Modish Mix Store Backend
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, Numeric, Enum, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
import enum

class PaymentStatus(str, enum.Enum):
    """Payment status enumeration"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"

class PaymentProvider(str, enum.Enum):
    """Payment provider enumeration"""
    MPESA = "mpesa"
    STRIPE = "stripe"
    AIRTEL_MONEY = "airtel_money"
    EQUITEL = "equitel"
    CASH = "cash"

class Payment(Base):
    """Payment model"""
    __tablename__ = "payments"
    
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), ForeignKey("currencies.code"), default="KES", nullable=False)
    exchange_rate = Column(Numeric(10, 6), default=1.0)
    provider = Column(
        Enum(
            PaymentProvider,
            name="payment_provider",
            create_type=False,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
    )
    status = Column(
        Enum(
            PaymentStatus,
            name="payment_status",
            create_type=False,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        default=PaymentStatus.PENDING.value,
    )
    transaction_id = Column(String(255), unique=True, index=True)
    mpesa_transaction_id = Column(String(255), index=True)
    phone_number = Column(String(20))
    reference = Column(String(255))
    description = Column(Text)
    payment_metadata = Column(Text)  # JSON string for additional data
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    order = relationship("Order", back_populates="payments")
    currency_info = relationship("Currency", foreign_keys=[currency])

# Create indexes for better performance
Index('idx_payments_order', Payment.order_id)
Index('idx_payments_status', Payment.status)
Index('idx_payments_provider', Payment.provider)
Index('idx_payments_transaction', Payment.transaction_id)
Index('idx_payments_mpesa', Payment.mpesa_transaction_id)
Index('idx_payments_phone', Payment.phone_number)
Index('idx_payments_currency', Payment.currency)
