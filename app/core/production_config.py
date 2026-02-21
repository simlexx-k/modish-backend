"""
Production Configuration for Modish Mix Store Backend
Contains production-specific settings and validations
"""

import os
from typing import Optional, Dict, Any
from pydantic_settings import BaseSettings
from pydantic import validator, Field, ConfigDict
from pydantic import model_validator
from app.core.logging import get_logger

logger = get_logger(__name__)

class ProductionSettings(BaseSettings):
    """Production-specific settings"""
    
    # Environment
    ENVIRONMENT: str = Field(default="production", env="ENVIRONMENT")
    DEBUG: bool = Field(default=False, env="DEBUG")
    
    # Database
    DATABASE_URL: str = Field(..., env="DATABASE_URL")
    DATABASE_POOL_SIZE: int = Field(default=20, env="DATABASE_POOL_SIZE")
    DATABASE_MAX_OVERFLOW: int = Field(default=30, env="DATABASE_MAX_OVERFLOW")
    DATABASE_POOL_TIMEOUT: int = Field(default=30, env="DATABASE_POOL_TIMEOUT")
    
    # Redis
    REDIS_URL: str = Field(..., env="REDIS_URL")
    REDIS_POOL_SIZE: int = Field(default=10, env="REDIS_POOL_SIZE")
    
    # Elasticsearch
    ELASTICSEARCH_URL: str = Field(..., env="ELASTICSEARCH_URL")
    ELASTICSEARCH_USERNAME: Optional[str] = Field(default=None, env="ELASTICSEARCH_USERNAME")
    ELASTICSEARCH_PASSWORD: Optional[str] = Field(default=None, env="ELASTICSEARCH_PASSWORD")
    
    # MinIO
    MINIO_ENDPOINT: str = Field(..., env="MINIO_ENDPOINT")
    MINIO_ACCESS_KEY: str = Field(..., env="MINIO_ACCESS_KEY")
    MINIO_SECRET_KEY: str = Field(..., env="MINIO_SECRET_KEY")
    MINIO_BUCKET_NAME: str = Field(..., env="MINIO_BUCKET_NAME")
    MINIO_SECURE: bool = Field(default=True, env="MINIO_SECURE")
    
    # Security
    SECRET_KEY: str = Field(..., env="SECRET_KEY")
    ALGORITHM: str = Field(default="HS256", env="ALGORITHM")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, env="ACCESS_TOKEN_EXPIRE_MINUTES")
    
    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = Field(default=60, env="RATE_LIMIT_PER_MINUTE")
    RATE_LIMIT_PER_HOUR: int = Field(default=1000, env="RATE_LIMIT_PER_HOUR")
    
    # M-Pesa Production
    MPESA_CONSUMER_KEY: str = Field(..., env="MPESA_CONSUMER_KEY")
    MPESA_CONSUMER_SECRET: str = Field(..., env="MPESA_CONSUMER_SECRET")
    MPESA_BUSINESS_SHORT_CODE: str = Field(..., env="MPESA_BUSINESS_SHORT_CODE")
    MPESA_PASSKEY: str = Field(..., env="MPESA_PASSKEY")
    MPESA_ENVIRONMENT: str = Field(default="production", env="MPESA_ENVIRONMENT")
    
    # Stripe Production
    STRIPE_SECRET_KEY: str = Field(..., env="STRIPE_SECRET_KEY")
    STRIPE_PUBLISHABLE_KEY: str = Field(..., env="STRIPE_PUBLISHABLE_KEY")
    STRIPE_WEBHOOK_SECRET: str = Field(..., env="STRIPE_WEBHOOK_SECRET")
    
    # KRA Production
    KRA_API_KEY: str = Field(..., env="KRA_API_KEY")
    KRA_API_SECRET: str = Field(..., env="KRA_API_SECRET")
    KRA_ENVIRONMENT: str = Field(default="production", env="KRA_ENVIRONMENT")
    
    # Monitoring
    SENTRY_DSN: Optional[str] = Field(default=None, env="SENTRY_DSN")
    LOG_LEVEL: str = Field(default="INFO", env="LOG_LEVEL")
    
    # Performance
    WORKER_PROCESSES: int = Field(default=4, env="WORKER_PROCESSES")
    WORKER_CONNECTIONS: int = Field(default=1000, env="WORKER_CONNECTIONS")
    
    # SSL/TLS
    SSL_CERT_FILE: Optional[str] = Field(default=None, env="SSL_CERT_FILE")
    SSL_KEY_FILE: Optional[str] = Field(default=None, env="SSL_KEY_FILE")
    
    # CORS
    ALLOWED_ORIGINS: str = Field(default="https://modishmix.com", env="ALLOWED_ORIGINS")

    # Compatibility layer: allow dev-style env var names to populate
    # required production fields if the prod-specific names are absent.
    @model_validator(mode="before")
    @classmethod
    def _compat_env_mappings(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        # Guard when pydantic passes a non-dict
        if not isinstance(data, dict):
            return data

        # MPESA_SHORTCODE -> MPESA_BUSINESS_SHORT_CODE
        if not data.get("MPESA_BUSINESS_SHORT_CODE"):
            short_code = data.get("MPESA_SHORTCODE") or data.get("mpesa_shortcode")
            if short_code:
                data["MPESA_BUSINESS_SHORT_CODE"] = short_code

        # KRA_CLIENT_SECRET -> KRA_API_SECRET
        if not data.get("KRA_API_SECRET"):
            kra_secret = data.get("KRA_CLIENT_SECRET") or data.get("kra_client_secret")
            if kra_secret:
                data["KRA_API_SECRET"] = kra_secret

        # KRA_CLIENT_ID -> KRA_API_KEY
        if not data.get("KRA_API_KEY"):
            kra_key = data.get("KRA_CLIENT_ID") or data.get("kra_client_id")
            if kra_key:
                data["KRA_API_KEY"] = kra_key

        return data
    
    @validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, v):
        if v not in ["production", "staging"]:
            raise ValueError("ENVIRONMENT must be 'production' or 'staging'")
        return v
    
    @validator("MPESA_ENVIRONMENT")
    def validate_mpesa_environment(cls, v):
        if v not in ["sandbox", "production"]:
            raise ValueError("MPESA_ENVIRONMENT must be 'sandbox' or 'production'")
        return v
    
    @validator("KRA_ENVIRONMENT")
    def validate_kra_environment(cls, v):
        if v not in ["test", "production"]:
            raise ValueError("KRA_ENVIRONMENT must be 'test' or 'production'")
        return v
    
    @validator("DATABASE_URL")
    def validate_database_url(cls, v):
        if not v.startswith(("postgresql://", "postgresql+asyncpg://")):
            raise ValueError("DATABASE_URL must be a valid PostgreSQL URL")
        return v
    
    @validator("REDIS_URL")
    def validate_redis_url(cls, v):
        if not v.startswith(("redis://", "rediss://")):
            raise ValueError("REDIS_URL must be a valid Redis URL")
        return v
    
    class Config:
        env_file = ".env.production"
        case_sensitive = True

class ProductionConfig:
    """Production configuration manager"""
    
    def __init__(self):
        self.settings = ProductionSettings()
        self._validate_production_requirements()
    
    def _validate_production_requirements(self):
        """Validate that all required production settings are present"""
        required_fields = [
            "DATABASE_URL",
            "REDIS_URL", 
            "ELASTICSEARCH_URL",
            "MINIO_ENDPOINT",
            "MINIO_ACCESS_KEY",
            "MINIO_SECRET_KEY",
            "SECRET_KEY",
            "MPESA_CONSUMER_KEY",
            "MPESA_CONSUMER_SECRET",
            "STRIPE_SECRET_KEY",
            "KRA_API_KEY"
        ]
        
        missing_fields = []
        for field in required_fields:
            if not getattr(self.settings, field, None):
                missing_fields.append(field)
        
        if missing_fields:
            raise ValueError(f"Missing required production environment variables: {', '.join(missing_fields)}")
        
        logger.info("Production configuration validation passed")
    
    def get_database_config(self) -> Dict[str, Any]:
        """Get database configuration for production"""
        return {
            "url": self.settings.DATABASE_URL,
            "pool_size": self.settings.DATABASE_POOL_SIZE,
            "max_overflow": self.settings.DATABASE_MAX_OVERFLOW,
            "pool_timeout": self.settings.DATABASE_POOL_TIMEOUT,
            "echo": False,
            "pool_pre_ping": True,
            "pool_recycle": 3600
        }
    
    def get_redis_config(self) -> Dict[str, Any]:
        """Get Redis configuration for production"""
        return {
            "url": self.settings.REDIS_URL,
            "pool_size": self.settings.REDIS_POOL_SIZE,
            "decode_responses": True,
            "retry_on_timeout": True,
            "health_check_interval": 30
        }
    
    def get_elasticsearch_config(self) -> Dict[str, Any]:
        """Get Elasticsearch configuration for production"""
        config = {
            "hosts": [self.settings.ELASTICSEARCH_URL],
            "retry_on_timeout": True,
            "max_retries": 3,
            "timeout": 30
        }
        
        if self.settings.ELASTICSEARCH_USERNAME and self.settings.ELASTICSEARCH_PASSWORD:
            config["http_auth"] = (
                self.settings.ELASTICSEARCH_USERNAME,
                self.settings.ELASTICSEARCH_PASSWORD
            )
        
        return config
    
    def get_minio_config(self) -> Dict[str, Any]:
        """Get MinIO configuration for production"""
        return {
            "endpoint": self.settings.MINIO_ENDPOINT,
            "access_key": self.settings.MINIO_ACCESS_KEY,
            "secret_key": self.settings.MINIO_SECRET_KEY,
            "secure": self.settings.MINIO_SECURE,
            "bucket_name": self.settings.MINIO_BUCKET_NAME
        }
    
    def get_security_config(self) -> Dict[str, Any]:
        """Get security configuration for production"""
        return {
            "secret_key": self.settings.SECRET_KEY,
            "algorithm": self.settings.ALGORITHM,
            "access_token_expire_minutes": self.settings.ACCESS_TOKEN_EXPIRE_MINUTES,
            "rate_limit_per_minute": self.settings.RATE_LIMIT_PER_MINUTE,
            "rate_limit_per_hour": self.settings.RATE_LIMIT_PER_HOUR
        }
    
    def get_payment_config(self) -> Dict[str, Any]:
        """Get payment configuration for production"""
        return {
            "mpesa": {
                "consumer_key": self.settings.MPESA_CONSUMER_KEY,
                "consumer_secret": self.settings.MPESA_CONSUMER_SECRET,
                "business_short_code": self.settings.MPESA_BUSINESS_SHORT_CODE,
                "passkey": self.settings.MPESA_PASSKEY,
                "environment": self.settings.MPESA_ENVIRONMENT
            },
            "stripe": {
                "secret_key": self.settings.STRIPE_SECRET_KEY,
                "publishable_key": self.settings.STRIPE_PUBLISHABLE_KEY,
                "webhook_secret": self.settings.STRIPE_WEBHOOK_SECRET
            }
        }
    
    def get_kra_config(self) -> Dict[str, Any]:
        """Get KRA configuration for production"""
        return {
            "api_key": self.settings.KRA_API_KEY,
            "api_secret": self.settings.KRA_API_SECRET,
            "environment": self.settings.KRA_ENVIRONMENT
        }
    
    def get_monitoring_config(self) -> Dict[str, Any]:
        """Get monitoring configuration for production"""
        return {
            "sentry_dsn": self.settings.SENTRY_DSN,
            "log_level": self.settings.LOG_LEVEL,
            "environment": self.settings.ENVIRONMENT
        }
    
    def get_performance_config(self) -> Dict[str, Any]:
        """Get performance configuration for production"""
        return {
            "worker_processes": self.settings.WORKER_PROCESSES,
            "worker_connections": self.settings.WORKER_CONNECTIONS,
            "ssl_cert_file": self.settings.SSL_CERT_FILE,
            "ssl_key_file": self.settings.SSL_KEY_FILE
        }

# Global production config instance
production_config = ProductionConfig()
