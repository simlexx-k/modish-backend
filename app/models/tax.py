"""
Tax and KRA compliance models for Modish Mix Store Backend
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, Numeric, Enum, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
import enum

class TaxType(str, enum.Enum):
    """Tax type enumeration"""
    VAT = "vat"  # Value Added Tax (16% in Kenya)
    EXCISE = "excise"  # Excise duty
    IMPORT = "import"  # Import duty
    EXPORT = "export"  # Export duty

class TaxStatus(str, enum.Enum):
    """Tax status enumeration"""
    PENDING = "pending"
    CALCULATED = "calculated"
    PAID = "paid"
    OVERDUE = "overdue"
    EXEMPT = "exempt"

class TaxRate(Base):
    """Tax rate configuration model"""
    __tablename__ = "tax_rates"
    
    id = Column(Integer, primary_key=True, index=True)
    tax_type = Column(Enum(TaxType), nullable=False)
    rate_percentage = Column(Numeric(5, 2), nullable=False)  # e.g., 16.00 for 16%
    effective_from = Column(DateTime(timezone=True), nullable=False)
    effective_to = Column(DateTime(timezone=True), nullable=True)  # NULL means currently active
    description = Column(Text)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    tax_calculations = relationship("TaxCalculation", back_populates="tax_rate")

class TaxCalculation(Base):
    """Tax calculation for orders and transactions"""
    __tablename__ = "tax_calculations"
    
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    tax_type = Column(Enum(TaxType), nullable=False)
    taxable_amount = Column(Numeric(12, 2), nullable=False)  # Amount before tax
    tax_amount = Column(Numeric(12, 2), nullable=False)  # Tax amount
    tax_rate_id = Column(Integer, ForeignKey("tax_rates.id"), nullable=False)
    status = Column(Enum(TaxStatus), default=TaxStatus.PENDING)
    calculated_at = Column(DateTime(timezone=True), server_default=func.now())
    paid_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    order = relationship("Order", back_populates="tax_calculations")
    tax_rate = relationship("TaxRate", back_populates="tax_calculations")

class VATReturn(Base):
    """VAT return for KRA compliance"""
    __tablename__ = "vat_returns"
    
    id = Column(Integer, primary_key=True, index=True)
    return_period = Column(String(7), nullable=False)  # Format: YYYY-MM
    filing_deadline = Column(DateTime(timezone=True), nullable=False)
    filed_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(50), default="pending")  # pending, filed, accepted, rejected
    
    # VAT amounts
    total_sales = Column(Numeric(15, 2), default=0)
    total_vat_output = Column(Numeric(15, 2), default=0)  # VAT on sales
    total_purchases = Column(Numeric(15, 2), default=0)
    total_vat_input = Column(Numeric(15, 2), default=0)  # VAT on purchases
    net_vat_payable = Column(Numeric(15, 2), default=0)  # Output - Input
    
    # KRA integration
    kra_reference = Column(String(100), nullable=True)
    kra_response = Column(Text, nullable=True)
    kra_filing_date = Column(DateTime(timezone=True), nullable=True)
    
    # Audit fields
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User")
    vat_transactions = relationship("VATTransaction", back_populates="vat_return")

class VATTransaction(Base):
    """Individual VAT transactions for returns"""
    __tablename__ = "vat_transactions"
    
    id = Column(Integer, primary_key=True, index=True)
    vat_return_id = Column(Integer, ForeignKey("vat_returns.id"), nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    transaction_type = Column(String(50), nullable=False)  # sale, purchase, adjustment
    taxable_amount = Column(Numeric(12, 2), nullable=False)
    vat_amount = Column(Numeric(12, 2), nullable=False)
    vat_rate = Column(Numeric(5, 2), nullable=False)
    transaction_date = Column(DateTime(timezone=True), nullable=False)
    
    # Relationships
    vat_return = relationship("VATReturn", back_populates="vat_transactions")
    order = relationship("Order")

class TaxCertificate(Base):
    """Tax certificates for customers"""
    __tablename__ = "tax_certificates"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    certificate_type = Column(String(50), nullable=False)  # vat_exemption, tax_clearance, etc.
    certificate_number = Column(String(100), unique=True, nullable=False)
    issue_date = Column(DateTime(timezone=True), nullable=False)
    expiry_date = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(50), default="active")  # active, expired, revoked
    certificate_data = Column(Text, nullable=True)  # JSON data for the certificate
    
    # KRA integration
    kra_verified = Column(Boolean, default=False)
    kra_verification_date = Column(DateTime(timezone=True), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User")

class TaxExemption(Base):
    """Tax exemption rules and configurations"""
    __tablename__ = "tax_exemptions"
    
    id = Column(Integer, primary_key=True, index=True)
    exemption_type = Column(String(100), nullable=False)  # zero_rated, exempt, reduced_rate
    description = Column(Text, nullable=False)
    applicable_products = Column(Text, nullable=True)  # JSON array of product IDs or categories
    applicable_customers = Column(Text, nullable=True)  # JSON array of customer types
    exemption_rate = Column(Numeric(5, 2), default=0)  # 0 for zero-rated, reduced rate otherwise
    effective_from = Column(DateTime(timezone=True), nullable=False)
    effective_to = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, default=True)
    
    # KRA compliance
    kra_exemption_code = Column(String(50), nullable=True)
    kra_approval_reference = Column(String(100), nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# Create indexes for better performance
Index('idx_tax_rates_type_active', TaxRate.tax_type, TaxRate.is_active)
Index('idx_tax_rates_effective', TaxRate.effective_from, TaxRate.effective_to)
Index('idx_tax_calculations_order', TaxCalculation.order_id)
Index('idx_tax_calculations_status', TaxCalculation.status)
Index('idx_vat_returns_period', VATReturn.return_period)
Index('idx_vat_returns_status', VATReturn.status)
Index('idx_vat_transactions_return', VATTransaction.vat_return_id)
Index('idx_vat_transactions_order', VATTransaction.order_id)
Index('idx_tax_certificates_user', TaxCertificate.user_id)
Index('idx_tax_certificates_number', TaxCertificate.certificate_number)
Index('idx_tax_exemptions_type', TaxExemption.exemption_type)
Index('idx_tax_exemptions_active', TaxExemption.is_active)
