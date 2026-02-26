"""
Configuration settings for Modish Mix Store Backend API
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from typing import List, Optional
import os

class Settings(BaseSettings):
    # Allow extra env vars and set .env file
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore",
    )
    """Application settings"""
    
    # Application
    APP_NAME: str = "Modish Mix Store API"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8005
    
    # CORS
    ALLOWED_HOSTS: str = "*"
    
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:password@localhost:5432/modish_mix"
    DATABASE_ECHO: bool = False
    DB_AUTO_CREATE_SCHEMA: bool = False
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_PASSWORD: Optional[str] = None
    
    # Elasticsearch
    ELASTICSEARCH_URL: str = "http://localhost:9200"
    ELASTICSEARCH_USERNAME: Optional[str] = None
    ELASTICSEARCH_PASSWORD: Optional[str] = None
    ELASTICSEARCH_INDEX_PREFIX: str = "modish"
    
    # Security
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # M-Pesa Configuration
    MPESA_CONSUMER_KEY: str = ""
    MPESA_CONSUMER_SECRET: str = ""
    MPESA_PASSKEY: str = ""
    MPESA_SHORTCODE: str = ""
    MPESA_ENVIRONMENT: str = "sandbox"  # sandbox or production
    MPESA_CALLBACK_URL: Optional[str] = None
    MPESA_BASE_URL: Optional[str] = None
    BACKEND_BASE_URL: Optional[str] = None
    
    # Stripe Configuration
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    
    # Africa's Talking (SMS/USSD)
    AFRICAS_TALKING_API_KEY: str = ""
    AFRICAS_TALKING_USERNAME: str = ""
    AFRICAS_TALKING_SHORTCODE: str = ""
    
    # WhatsApp Business API
    WHATSAPP_BUSINESS_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    
    # KRA Integration
    KRA_CLIENT_ID: str = ""
    KRA_CLIENT_SECRET: str = ""
    KRA_ENVIRONMENT: str = "sandbox"  # sandbox or production
    
    # File Storage
    STORAGE_BACKEND: str = "local"  # local, s3, gcs
    UPLOAD_DIR: str = "uploads"
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    
    # MinIO (Local S3-compatible storage)
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET_NAME: str = "modish-mix"
    MINIO_SECURE: bool = False
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 100
    RATE_LIMIT_PER_HOUR: int = 1000
    
    # Cache
    CACHE_TTL: int = 300  # 5 minutes
    
    # Exchange Rates
    EXCHANGE_RATE_API_URL: str = "https://api.exchangerate-api.com/v4/latest/KES"
    EXCHANGE_RATE_UPDATE_INTERVAL: int = 3600  # 1 hour
    
    # Multi-Tenancy Configuration
    MULTI_TENANCY_ENABLED: bool = False  # Start as unified, enable later
    DEFAULT_TENANT_ID: str = "unified"    # Single tenant for unified mode
    DEFAULT_TENANT_NAME: str = "Modish Mix Store"
    DEFAULT_TENANT_SLUG: str = "modish-mix"
    DEFAULT_TENANT_PLAN: str = "enterprise"  # Give unified tenant all features
    
    # Additional Database Configuration
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_POOL_TIMEOUT: int = 30
    
    # Additional Redis Configuration
    REDIS_POOL_SIZE: int = 5
    
    # Worker Configuration
    WORKER_PROCESSES: int = 1
    WORKER_CONNECTIONS: int = 100
    
    # Monitoring Configuration
    SENTRY_DSN: Optional[str] = None
    
    # CORS Configuration
    # Common dev origins; add Vite defaults too
    ALLOWED_ORIGINS: str = (
        "http://localhost:3000,"
        "http://localhost:8080,"
        "http://127.0.0.1:3000,"
        "http://localhost:3001,"
        "http://localhost:5180,"
        "https://modish.a3slabs.co.ke,"
        "https://modish-storefront.vercel.app"
    )
    # Allow all localhost ports by default in development (fallback if not set)
    # Note: use single backslash in regex (\d) — don't double-escape
    ALLOWED_ORIGIN_REGEX: Optional[str] = r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"

    # Frontend Base URL (for OAuth callbacks)
    FRONTEND_BASE_URL: str = "http://localhost:3000"

    # WorkOS (User Management / OAuth)
    WORKOS_API_KEY: Optional[str] = None
    WORKOS_CLIENT_ID: Optional[str] = None
    WORKOS_REDIRECT_URI: str = "http://localhost:8005/api/v1/auth/workos/callback"
    WORKOS_PROVIDER: Optional[str] = None  # e.g., 'google', 'microsoft'
    # WorkOS SSO (SAML/OIDC Connections)
    WORKOS_SSO_REDIRECT_URI: str = "http://localhost:8005/api/v1/auth/sso/callback"
    WORKOS_SSO_CONNECTION_ID: Optional[str] = None
    
    @field_validator('ALLOWED_ORIGINS', mode='after')
    @classmethod
    def parse_allowed_origins(cls, v):
        if isinstance(v, str):
            # Handle comma-separated string
            v = v.strip()
            if not v:
                return []
            return [origin.strip() for origin in v.split(',') if origin.strip()]
        return v
    
    @field_validator('ALLOWED_HOSTS', mode='after')
    @classmethod
    def parse_allowed_hosts(cls, v):
        if isinstance(v, str):
            if v == '*':
                return ["*"]
            # Handle comma-separated string
            return [host.strip() for host in v.split(',')]
        return v
    
    @field_validator('ALLOWED_ORIGIN_REGEX', mode='after')
    @classmethod
    def normalize_origin_regex(cls, v):
        # Treat empty strings as None so defaults/fallbacks can apply
        if isinstance(v, str) and not v.strip():
            return None
        return v
    
    # Note: Pydantic v2 uses model_config; do not define inner Config

# Create settings instance
settings = Settings()

# Validate required settings in production
if settings.ENVIRONMENT == "production":
    required_vars = [
        "SECRET_KEY",
        "DATABASE_URL",
        "REDIS_URL"
    ]
    
    missing_vars = [var for var in required_vars if not getattr(settings, var)]
    if missing_vars:
        raise ValueError(f"Missing required environment variables: {missing_vars}")
