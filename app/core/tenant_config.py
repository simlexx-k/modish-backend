"""
Multi-Tenancy Configuration for Modish Mix Store Backend
Configuration settings and defaults for the multi-tenancy system
"""

from typing import Dict, Any
from pydantic import BaseSettings


class TenantConfig(BaseSettings):
    """Multi-tenancy configuration settings"""
    
    # Default tenant settings
    DEFAULT_COUNTRY: str = "KE"
    DEFAULT_CURRENCY: str = "KES"
    DEFAULT_LANGUAGE: str = "EN"
    DEFAULT_TIMEZONE: str = "Africa/Nairobi"
    
    # Plan configurations
    BASIC_PLAN_LIMITS: Dict[str, Any] = {
        "max_users": 5,
        "max_products": 1000,
        "max_orders_per_month": 1000,
        "features_enabled": {
            "analytics": True,
            "advanced_search": False,
            "bulk_operations": False,
            "api_access": False,
            "custom_domain": False,
            "white_label": False,
            "priority_support": False
        }
    }
    
    PROFESSIONAL_PLAN_LIMITS: Dict[str, Any] = {
        "max_users": 20,
        "max_products": 10000,
        "max_orders_per_month": 10000,
        "features_enabled": {
            "analytics": True,
            "advanced_search": True,
            "bulk_operations": True,
            "api_access": True,
            "custom_domain": False,
            "white_label": False,
            "priority_support": False
        }
    }
    
    ENTERPRISE_PLAN_LIMITS: Dict[str, Any] = {
        "max_users": 100,
        "max_products": 100000,
        "max_orders_per_month": 100000,
        "features_enabled": {
            "analytics": True,
            "advanced_search": True,
            "bulk_operations": True,
            "api_access": True,
            "custom_domain": True,
            "white_label": True,
            "priority_support": True
        }
    }
    
    # Billing cycles
    BILLING_CYCLES: list = ["monthly", "quarterly", "yearly"]
    
    # Default business hours
    DEFAULT_BUSINESS_HOURS: Dict[str, Any] = {
        "monday": {"open": "09:00", "close": "18:00"},
        "tuesday": {"open": "09:00", "close": "18:00"},
        "wednesday": {"open": "09:00", "close": "18:00"},
        "thursday": {"open": "09:00", "close": "18:00"},
        "friday": {"open": "09:00", "close": "18:00"},
        "saturday": {"open": "09:00", "close": "17:00"},
        "sunday": {"open": "10:00", "close": "16:00"}
    }
    
    # Default delivery zones
    DEFAULT_DELIVERY_ZONES: list = [
        {"county": "Nairobi", "delivery_fee": 500.0, "delivery_time": "1-2 days"},
        {"county": "Mombasa", "delivery_fee": 800.0, "delivery_time": "2-3 days"},
        {"county": "Kisumu", "delivery_fee": 700.0, "delivery_time": "2-3 days"}
    ]
    
    # Default payment methods
    DEFAULT_PAYMENT_METHODS: list = ["mpesa", "stripe", "bank_transfer"]
    
    # KRA integration defaults
    DEFAULT_VAT_RATE: str = "16.0"
    DEFAULT_TAX_EXEMPT_CATEGORIES: list = ["books", "educational_materials", "medical_supplies"]
    
    # Security defaults
    DEFAULT_SESSION_TIMEOUT: int = 3600  # 1 hour
    DEFAULT_PASSWORD_POLICY: Dict[str, Any] = {
        "min_length": 8,
        "require_uppercase": True,
        "require_lowercase": True,
        "require_numbers": True,
        "require_special_chars": True
    }
    
    # Rate limiting defaults
    RATE_LIMITS: Dict[str, Dict[str, int]] = {
        "basic": {
            "requests_per_minute": 60,
            "requests_per_hour": 1000,
            "requests_per_day": 10000
        },
        "professional": {
            "requests_per_minute": 120,
            "requests_per_hour": 2000,
            "requests_per_day": 20000
        },
        "enterprise": {
            "requests_per_minute": 300,
            "requests_per_hour": 5000,
            "requests_per_day": 50000
        }
    }
    
    # Tenant activation settings
    AUTO_ACTIVATE_TENANTS: bool = False
    REQUIRE_EMAIL_VERIFICATION: bool = True
    REQUIRE_PHONE_VERIFICATION: bool = False
    REQUIRE_BUSINESS_VERIFICATION: bool = False
    
    # Notification defaults
    DEFAULT_NOTIFICATION_PREFERENCES: Dict[str, Any] = {
        "email": {
            "order_updates": True,
            "promotions": True,
            "newsletter": False,
            "security_alerts": True
        },
        "sms": {
            "order_updates": True,
            "promotions": False,
            "security_alerts": True
        },
        "push": {
            "order_updates": True,
            "promotions": True,
            "security_alerts": True
        }
    }
    
    # Analytics defaults
    DEFAULT_CONVERSION_GOALS: list = [
        "purchase_completed",
        "account_created",
        "newsletter_signup",
        "product_viewed"
    ]
    
    # Custom field templates
    CUSTOM_FIELD_TEMPLATES: Dict[str, Dict[str, Any]] = {
        "business_type": {
            "type": "select",
            "options": ["retail", "wholesale", "manufacturing", "service"],
            "required": True
        },
        "business_size": {
            "type": "select",
            "options": ["micro", "small", "medium", "large"],
            "required": True
        },
        "preferred_contact_method": {
            "type": "select",
            "options": ["email", "phone", "whatsapp"],
            "required": False
        }
    }
    
    class Config:
        env_prefix = "TENANT_"


# Global tenant configuration instance
tenant_config = TenantConfig()
