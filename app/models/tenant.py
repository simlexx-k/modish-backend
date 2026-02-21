"""
Multi-Tenancy Models for Modish Mix Store Backend
Manages multiple store instances with data isolation
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, JSON, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
from datetime import datetime
import enum


class TenantStatus(str, enum.Enum):
    """Tenant status enumeration"""
    ACTIVE = "active"
    SUSPENDED = "suspended"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"
    PENDING_ACTIVATION = "pending_activation"


class TenantPlan(str, enum.Enum):
    """Tenant subscription plan enumeration"""
    BASIC = "basic"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"
    CUSTOM = "custom"


class Tenant(Base):
    """Tenant/Store instance model"""
    __tablename__ = "tenants"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, index=True, nullable=False)
    description = Column(Text)
    
    # Contact Information
    contact_email = Column(String(255), nullable=False)
    contact_phone = Column(String(20))
    website_url = Column(String(255))
    
    # Business Information
    business_name = Column(String(255), nullable=False)
    business_registration_number = Column(String(100))
    tax_pin = Column(String(20))
    vat_number = Column(String(20))
    
    # Location Information
    country = Column(String(3), default="KE", nullable=False)
    county = Column(String(100))
    city = Column(String(100))
    address = Column(Text)
    postal_code = Column(String(20))
    
    # Configuration
    default_currency = Column(String(3), default="KES", nullable=False)
    default_language = Column(String(2), default="EN", nullable=False)
    timezone = Column(String(50), default="Africa/Nairobi", nullable=False)
    
    # Subscription & Billing
    plan = Column(String(20), default=TenantPlan.BASIC, nullable=False)
    subscription_start_date = Column(DateTime(timezone=True))
    subscription_end_date = Column(DateTime(timezone=True))
    billing_cycle = Column(String(20), default="monthly")
    
    # Status & Limits
    status = Column(String(20), default=TenantStatus.PENDING_ACTIVATION, nullable=False)
    max_users = Column(Integer, default=5)
    max_products = Column(Integer, default=1000)
    max_orders_per_month = Column(Integer, default=1000)
    
    # Features & Permissions
    features_enabled = Column(JSON, default=dict)
    custom_settings = Column(JSON, default=dict)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    activated_at = Column(DateTime(timezone=True))
    suspended_at = Column(DateTime(timezone=True))
    
    # Relationships
    users = relationship("TenantUser", back_populates="tenant")
    configurations = relationship("TenantConfiguration", back_populates="tenant")
    
    def __repr__(self):
        return f"<Tenant(id={self.id}, name='{self.name}', tenant_id='{self.tenant_id}')>"


class TenantConfiguration(Base):
    """Tenant-specific configuration settings"""
    __tablename__ = "tenant_configurations"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    
    # Store Configuration
    store_logo_url = Column(String(500))
    store_banner_url = Column(String(500))
    store_theme = Column(String(50), default="default")
    store_favicon_url = Column(String(500))
    
    # Business Hours
    business_hours = Column(JSON, default=dict)
    
    # Delivery Configuration
    delivery_zones = Column(JSON, default=list)
    pickup_locations = Column(JSON, default=list)
    delivery_fees = Column(JSON, default=dict)
    
    # Payment Configuration
    accepted_payment_methods = Column(JSON, default=list)
    payment_terms = Column(Text)
    
    # Notification Configuration
    notification_preferences = Column(JSON, default=dict)
    sms_provider_config = Column(JSON, default=dict)
    whatsapp_config = Column(JSON, default=dict)
    
    # KRA & Tax Configuration
    kra_integration_enabled = Column(Boolean, default=True)
    vat_rate = Column(String(10), default="16.0")
    tax_exempt_categories = Column(JSON, default=list)
    
    # Security Configuration
    password_policy = Column(JSON, default=dict)
    session_timeout = Column(Integer, default=3600)
    mfa_required = Column(Boolean, default=False)
    
    # Analytics Configuration
    analytics_enabled = Column(Boolean, default=True)
    tracking_code = Column(Text)
    conversion_goals = Column(JSON, default=list)
    
    # Custom Fields
    custom_fields = Column(JSON, default=dict)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    tenant = relationship("Tenant", back_populates="configurations")
    
    def __repr__(self):
        return f"<TenantConfiguration(id={self.id}, tenant_id={self.tenant_id})>"


class TenantUser(Base):
    """User-tenant relationship for multi-tenancy"""
    __tablename__ = "tenant_users"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Role within this tenant
    role = Column(String(50), default="customer", nullable=False)
    permissions = Column(JSON, default=list)
    
    # Status within tenant
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False)
    
    # Access control
    can_access_admin = Column(Boolean, default=False)
    can_manage_products = Column(Boolean, default=False)
    can_manage_orders = Column(Boolean, default=False)
    can_manage_users = Column(Boolean, default=False)
    can_view_analytics = Column(Boolean, default=False)
    
    # Metadata
    joined_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_access_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    tenant = relationship("Tenant", back_populates="users")
    user = relationship("User")
    
    def __repr__(self):
        return f"<TenantUser(id={self.id}, tenant_id={self.tenant_id}, user_id={self.user_id})>"


# Create indexes for better performance
Index('idx_tenants_tenant_id', Tenant.tenant_id)
Index('idx_tenants_slug', Tenant.slug)
Index('idx_tenants_status', Tenant.status)
Index('idx_tenants_plan', Tenant.plan)
Index('idx_tenants_country', Tenant.country)
Index('idx_tenants_county', Tenant.county)

Index('idx_tenant_configurations_tenant_id', TenantConfiguration.tenant_id)

Index('idx_tenant_users_tenant_id', TenantUser.tenant_id)
Index('idx_tenant_users_user_id', TenantUser.user_id)
Index('idx_tenant_users_role', TenantUser.role)
Index('idx_tenant_users_active', TenantUser.is_active)
