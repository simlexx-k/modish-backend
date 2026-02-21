"""
Multi-Tenancy Pydantic Schemas for Modish Mix Store Backend
Data validation and serialization for tenant management
"""

from pydantic import BaseModel, Field, validator, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class TenantStatus(str, Enum):
    """Tenant status enumeration"""
    ACTIVE = "active"
    SUSPENDED = "suspended"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"
    PENDING_ACTIVATION = "pending_activation"


class TenantPlan(str, Enum):
    """Tenant subscription plan enumeration"""
    BASIC = "basic"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"
    CUSTOM = "custom"


class TenantRole(str, Enum):
    """User role within a tenant"""
    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    STAFF = "staff"
    CUSTOMER = "customer"


# Base Tenant Schemas
class TenantBase(BaseModel):
    """Base tenant schema"""
    name: str = Field(..., min_length=2, max_length=255, description="Store name")
    slug: str = Field(..., min_length=2, max_length=100, description="URL-friendly store identifier")
    description: Optional[str] = Field(None, max_length=1000, description="Store description")
    
    # Contact Information
    contact_email: EmailStr = Field(..., description="Primary contact email")
    contact_phone: Optional[str] = Field(None, max_length=20, description="Contact phone number")
    website_url: Optional[str] = Field(None, max_length=255, description="Store website URL")
    
    # Business Information
    business_name: str = Field(..., min_length=2, max_length=255, description="Legal business name")
    business_registration_number: Optional[str] = Field(None, max_length=100, description="KRA business registration number")
    tax_pin: Optional[str] = Field(None, max_length=20, description="KRA tax PIN")
    vat_number: Optional[str] = Field(None, max_length=20, description="KRA VAT number")
    
    # Location Information
    country: str = Field(default="KE", max_length=3, description="ISO country code")
    county: Optional[str] = Field(None, max_length=100, description="Kenyan county")
    city: Optional[str] = Field(None, max_length=100, description="City")
    address: Optional[str] = Field(None, max_length=500, description="Street address")
    postal_code: Optional[str] = Field(None, max_length=20, description="Postal code")
    
    # Configuration
    default_currency: str = Field(default="KES", max_length=3, description="Default currency")
    default_language: str = Field(default="EN", max_length=2, description="Default language")
    timezone: str = Field(default="Africa/Nairobi", max_length=50, description="Store timezone")
    
    # Subscription & Billing
    plan: TenantPlan = Field(default=TenantPlan.BASIC, description="Subscription plan")
    billing_cycle: str = Field(default="monthly", description="Billing cycle")
    
    # Features & Permissions
    features_enabled: Dict[str, Any] = Field(default_factory=dict, description="Feature flags")
    custom_settings: Dict[str, Any] = Field(default_factory=dict, description="Custom settings")


class TenantCreate(TenantBase):
    """Schema for creating a new tenant"""
    owner_user_id: int = Field(..., description="ID of the user who will be the tenant owner")
    
    @validator('slug')
    def validate_slug(cls, v):
        """Validate slug format"""
        if not v.replace('-', '').replace('_', '').isalnum():
            raise ValueError('Slug must contain only alphanumeric characters, hyphens, and underscores')
        return v.lower()


class TenantUpdate(BaseModel):
    """Schema for updating tenant information"""
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    contact_email: Optional[EmailStr] = None
    contact_phone: Optional[str] = Field(None, max_length=20)
    website_url: Optional[str] = Field(None, max_length=255)
    business_name: Optional[str] = Field(None, min_length=2, max_length=255)
    business_registration_number: Optional[str] = Field(None, max_length=100)
    tax_pin: Optional[str] = Field(None, max_length=20)
    vat_number: Optional[str] = Field(None, max_length=20)
    county: Optional[str] = Field(None, max_length=100)
    city: Optional[str] = Field(None, max_length=100)
    address: Optional[str] = Field(None, max_length=500)
    postal_code: Optional[str] = Field(None, max_length=20)
    default_currency: Optional[str] = Field(None, max_length=3)
    default_language: Optional[str] = Field(None, max_length=2)
    timezone: Optional[str] = Field(None, max_length=50)
    plan: Optional[TenantPlan] = None
    billing_cycle: Optional[str] = None
    features_enabled: Optional[Dict[str, Any]] = None
    custom_settings: Optional[Dict[str, Any]] = None


class TenantResponse(TenantBase):
    """Schema for tenant response"""
    id: int
    tenant_id: str
    status: TenantStatus
    max_users: int
    max_products: int
    max_orders_per_month: int
    subscription_start_date: Optional[datetime] = None
    subscription_end_date: Optional[datetime] = None
    activated_at: Optional[datetime] = None
    suspended_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class TenantListResponse(BaseModel):
    """Schema for tenant list response"""
    tenants: List[TenantResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# Tenant Configuration Schemas
class TenantConfigurationBase(BaseModel):
    """Base tenant configuration schema"""
    store_logo_url: Optional[str] = Field(None, max_length=500)
    store_banner_url: Optional[str] = Field(None, max_length=500)
    store_theme: str = Field(default="default", max_length=50)
    store_favicon_url: Optional[str] = Field(None, max_length=500)
    
    # Business Hours
    business_hours: Dict[str, Any] = Field(default_factory=dict)
    
    # Delivery Configuration
    delivery_zones: List[Dict[str, Any]] = Field(default_factory=list)
    pickup_locations: List[Dict[str, Any]] = Field(default_factory=list)
    delivery_fees: Dict[str, Any] = Field(default_factory=dict)
    
    # Payment Configuration
    accepted_payment_methods: List[str] = Field(default_factory=list)
    payment_terms: Optional[str] = None
    
    # Notification Configuration
    notification_preferences: Dict[str, Any] = Field(default_factory=dict)
    sms_provider_config: Dict[str, Any] = Field(default_factory=dict)
    whatsapp_config: Dict[str, Any] = Field(default_factory=dict)
    
    # KRA & Tax Configuration
    kra_integration_enabled: bool = True
    vat_rate: str = Field(default="16.0", max_length=10)
    tax_exempt_categories: List[str] = Field(default_factory=list)
    
    # Security Configuration
    password_policy: Dict[str, Any] = Field(default_factory=dict)
    session_timeout: int = Field(default=3600, ge=300, le=86400)
    mfa_required: bool = False
    
    # Analytics Configuration
    analytics_enabled: bool = True
    tracking_code: Optional[str] = None
    conversion_goals: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Custom Fields
    custom_fields: Dict[str, Any] = Field(default_factory=dict)


class TenantConfigurationCreate(TenantConfigurationBase):
    """Schema for creating tenant configuration"""
    tenant_id: int = Field(..., description="Tenant ID")


class TenantConfigurationUpdate(BaseModel):
    """Schema for updating tenant configuration"""
    store_logo_url: Optional[str] = Field(None, max_length=500)
    store_banner_url: Optional[str] = Field(None, max_length=500)
    store_theme: Optional[str] = Field(None, max_length=50)
    store_favicon_url: Optional[str] = Field(None, max_length=500)
    business_hours: Optional[Dict[str, Any]] = None
    delivery_zones: Optional[List[Dict[str, Any]]] = None
    pickup_locations: Optional[List[Dict[str, Any]]] = None
    delivery_fees: Optional[Dict[str, Any]] = None
    accepted_payment_methods: Optional[List[str]] = None
    payment_terms: Optional[str] = None
    notification_preferences: Optional[Dict[str, Any]] = None
    sms_provider_config: Optional[Dict[str, Any]] = None
    whatsapp_config: Optional[Dict[str, Any]] = None
    kra_integration_enabled: Optional[bool] = None
    vat_rate: Optional[str] = Field(None, max_length=10)
    tax_exempt_categories: Optional[List[str]] = None
    password_policy: Optional[Dict[str, Any]] = None
    session_timeout: Optional[int] = Field(None, ge=300, le=86400)
    mfa_required: Optional[bool] = None
    analytics_enabled: Optional[bool] = None
    tracking_code: Optional[str] = None
    conversion_goals: Optional[List[Dict[str, Any]]] = None
    custom_fields: Optional[Dict[str, Any]] = None


class TenantConfigurationResponse(TenantConfigurationBase):
    """Schema for tenant configuration response"""
    id: int
    tenant_id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# Tenant User Schemas
class TenantUserBase(BaseModel):
    """Base tenant user schema"""
    role: TenantRole = Field(default=TenantRole.CUSTOMER, description="User role within tenant")
    permissions: List[str] = Field(default_factory=list, description="Specific permissions")
    
    # Access control
    can_access_admin: bool = Field(default=False, description="Access to admin panel")
    can_manage_products: bool = Field(default=False, description="Product management")
    can_manage_orders: bool = Field(default=False, description="Order management")
    can_manage_users: bool = Field(default=False, description="User management")
    can_view_analytics: bool = Field(default=False, description="Analytics access")


class TenantUserCreate(TenantUserBase):
    """Schema for creating tenant user relationship"""
    tenant_id: int = Field(..., description="Tenant ID")
    user_id: int = Field(..., description="User ID")
    
    @validator('role')
    def validate_role_permissions(cls, v, values):
        """Validate role and permissions consistency"""
        if v == TenantRole.OWNER:
            # Owner gets all permissions
            values['can_access_admin'] = True
            values['can_manage_products'] = True
            values['can_manage_orders'] = True
            values['can_manage_users'] = True
            values['can_view_analytics'] = True
        elif v == TenantRole.ADMIN:
            # Admin gets most permissions
            values['can_access_admin'] = True
            values['can_manage_products'] = True
            values['can_manage_orders'] = True
            values['can_manage_users'] = True
            values['can_view_analytics'] = True
        elif v == TenantRole.MANAGER:
            # Manager gets operational permissions
            values['can_access_admin'] = True
            values['can_manage_products'] = True
            values['can_manage_orders'] = True
            values['can_view_analytics'] = True
        elif v == TenantRole.STAFF:
            # Staff gets limited permissions
            values['can_access_admin'] = False
            values['can_manage_products'] = False
            values['can_manage_orders'] = True
            values['can_view_analytics'] = False
        return v


class TenantUserUpdate(BaseModel):
    """Schema for updating tenant user relationship"""
    role: Optional[TenantRole] = None
    permissions: Optional[List[str]] = None
    is_active: Optional[bool] = None
    is_verified: Optional[bool] = None
    can_access_admin: Optional[bool] = None
    can_manage_products: Optional[bool] = None
    can_manage_orders: Optional[bool] = None
    can_manage_users: Optional[bool] = None
    can_view_analytics: Optional[bool] = None


class TenantUserResponse(TenantUserBase):
    """Schema for tenant user response"""
    id: int
    tenant_id: int
    user_id: int
    is_active: bool
    is_verified: bool
    joined_at: datetime
    last_access_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# Tenant Management Schemas
class TenantStatusUpdate(BaseModel):
    """Schema for updating tenant status"""
    status: TenantStatus
    reason: Optional[str] = Field(None, max_length=500, description="Reason for status change")


class TenantPlanUpdate(BaseModel):
    """Schema for updating tenant plan"""
    plan: TenantPlan
    billing_cycle: Optional[str] = None
    custom_limits: Optional[Dict[str, int]] = None


class TenantBulkOperation(BaseModel):
    """Schema for bulk tenant operations"""
    tenant_ids: List[int] = Field(..., min_items=1, max_items=100)
    operation: str = Field(..., description="Operation to perform")
    parameters: Optional[Dict[str, Any]] = None


# Response schemas for tenant operations
class TenantOperationResponse(BaseModel):
    """Schema for tenant operation response"""
    success: bool
    message: str
    tenant_id: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


class TenantStatsResponse(BaseModel):
    """Schema for tenant statistics response"""
    total_tenants: int
    active_tenants: int
    suspended_tenants: int
    pending_tenants: int
    total_users: int
    total_products: int
    total_orders: int
    revenue_by_plan: Dict[str, float]
    tenants_by_county: Dict[str, int]
    tenants_by_plan: Dict[str, int]
