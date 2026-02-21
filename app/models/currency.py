"""
Currency and exchange rate models for Modish Mix Store Backend
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Numeric, Index, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base

class Currency(Base):
    """Currency model"""
    __tablename__ = "currencies"
    
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(3), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    symbol = Column(String(10), nullable=False)
    exchange_rate = Column(Numeric(10, 6), nullable=False)
    is_active = Column(Boolean, default=True)
    is_default = Column(Boolean, default=False)
    last_updated = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    exchange_rates_from = relationship("ExchangeRate", foreign_keys="ExchangeRate.from_currency", back_populates="from_currency_info")
    exchange_rates_to = relationship("ExchangeRate", foreign_keys="ExchangeRate.to_currency", back_populates="to_currency_info")
    user_preferences = relationship("UserPreferences", back_populates="currency")
    products = relationship("Product", back_populates="currency_info")
    orders = relationship("Order", back_populates="currency_info")
    payments = relationship("Payment", back_populates="currency_info")

class ExchangeRate(Base):
    """Exchange rate model"""
    __tablename__ = "exchange_rates"
    
    id = Column(Integer, primary_key=True, index=True)
    from_currency = Column(String(3), ForeignKey("currencies.code"), nullable=False)
    to_currency = Column(String(3), ForeignKey("currencies.code"), nullable=False)
    rate = Column(Numeric(10, 6), nullable=False)
    source = Column(String(100), nullable=False)
    valid_from = Column(DateTime(timezone=True), nullable=False)
    valid_to = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    from_currency_info = relationship("Currency", foreign_keys=[from_currency], back_populates="exchange_rates_from")
    to_currency_info = relationship("Currency", foreign_keys=[to_currency], back_populates="exchange_rates_to")

# Create indexes for better performance
Index('idx_currencies_code', Currency.code)
Index('idx_currencies_default', Currency.is_default)
Index('idx_exchange_rates_currencies', ExchangeRate.from_currency, ExchangeRate.to_currency)
Index('idx_exchange_rates_validity', ExchangeRate.valid_from, ExchangeRate.valid_to)
