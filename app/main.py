"""
Modish Mix Store - FastAPI Backend Application
Main application entry point
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import time
import logging

from app.core.config import settings
from app.core.logging import setup_logging
from app.core.security import SecurityMiddleware, RateLimitMiddleware
from app.core.errors import (
    modish_mix_exception_handler,
    validation_exception_handler,
    http_exception_handler,
    general_exception_handler,
    ModishMixException,
    ValidationError
)
from fastapi import HTTPException
from app.core.monitoring import start_monitoring, health_checker, system_monitor, application_monitor
from app.core.performance import cache_manager
from app.api.v1.api import api_router, admin_router
from app.core.multi_tenancy import multi_tenancy_service
from app.db.database import engine, init_db
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.middleware.tenant_middleware import TenantMiddleware, TenantContextMiddleware

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    logger.info("Starting Modish Mix Store Backend API...")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"Debug mode: {settings.DEBUG}")

    if settings.DB_AUTO_CREATE_SCHEMA:
        try:
            await init_db()
        except Exception as exc:
            logger.exception("Database initialization failed", exc_info=exc)
            raise

    # Initialize unified tenant if multi-tenancy is disabled
    if not settings.MULTI_TENANCY_ENABLED:
        try:
            logger.info("Multi-tenancy disabled - initializing unified tenant")
            # Create a session for ORM operations
            async with AsyncSession(engine) as session:
                # Only attempt if tenants table exists
                try:
                    exists = await session.scalar(text("SELECT to_regclass('public.tenants')"))
                except Exception:
                    exists = None
                if exists:
                    await multi_tenancy_service.ensure_unified_tenant_exists(session)
                else:
                    logger.info("Tenants table not found; skipping unified tenant initialization")
            logger.info("Unified tenant initialization completed")
        except Exception as e:
            logger.error(f"Failed to initialize unified tenant: {e}")
            # Don't fail startup for tenant issues
    else:
        logger.info("Multi-tenancy enabled - skipping unified tenant initialization")
    
    # Start monitoring services
    try:
        # Start monitoring in the current async context
        await start_monitoring()
        logger.info("Monitoring services started successfully")
    except Exception as e:
        logger.error(f"Failed to start monitoring services: {e}")
        # Don't fail startup for monitoring issues
    
    yield
    
    # Shutdown
    logger.info("Shutting down Modish Mix Store Backend API...")

# Unified tenant initialization moved to lifespan context manager

def create_application() -> FastAPI:
    """Create and configure FastAPI application"""
    
    app = FastAPI(
        title="Modish Mix Store API",
        description="High-performance e-commerce backend API for the Kenyan market",
        version="1.0.0",
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
        openapi_url="/openapi.json" if settings.DEBUG else None,
        lifespan=lifespan
    )
    
    # Add custom exception handlers
    app.add_exception_handler(ModishMixException, modish_mix_exception_handler)
    app.add_exception_handler(ValidationError, validation_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(Exception, general_exception_handler)
    
    # CORS middleware (add early so it can handle preflight before other middleware)
    # Build CORS settings with dev-friendly fallback
    _origins = settings.ALLOWED_ORIGINS
    if isinstance(_origins, str):
        _origins = [o.strip() for o in _origins.split(',') if o.strip()]
    _regex = settings.ALLOWED_ORIGIN_REGEX
    # In development, if no explicit regex is set, allow all localhost ports
    if settings.ENVIRONMENT != 'production' and not _regex:
        _regex = r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_origins or [],
        allow_origin_regex=_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Security middleware
    app.add_middleware(SecurityMiddleware)
    
    # Rate limiting middleware
    app.add_middleware(RateLimitMiddleware)
    
    # Trusted host middleware
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.ALLOWED_HOSTS
    )
    
    # Request timing and monitoring middleware
    @app.middleware("http")
    async def add_process_time_header(request: Request, call_next):
        start_time = time.time()
        
        try:
            response = await call_next(request)
            process_time = time.time() - start_time
            
            # Add timing header
            response.headers["X-Process-Time"] = str(process_time)
            
            # Record metrics for monitoring
            await application_monitor.record_request(process_time, is_error=False)
            
            return response
            
        except Exception as e:
            process_time = time.time() - start_time
            
            # Record error metrics
            await application_monitor.record_request(process_time, is_error=True)
            
            # Re-raise the exception for proper error handling
            raise
    
    # Include API routers
    app.include_router(api_router, prefix="/api/v1")
    app.include_router(admin_router, prefix="/api/v1/admin")
    
    # Enhanced health check endpoint
    @app.get("/health")
    async def health_check():
        """Enhanced health check with detailed status"""
        try:
            # Get overall health status
            overall_health = health_checker.get_overall_health()
            
            # Get recent health check results
            recent_checks = health_checker.get_health_history(limit=1)
            
            # Get system metrics
            system_metrics = await system_monitor.collect_system_metrics()
            
            # Get application metrics
            app_metrics = await application_monitor.get_application_metrics()
            
            return {
                "status": overall_health.value,
                "service": "Modish Mix Store API",
                "version": "1.0.0",
                "environment": settings.ENVIRONMENT,
                "timestamp": time.time(),
                "health": {
                    "overall": overall_health.value,
                    "last_check": recent_checks[0] if recent_checks else None
                },
                "system": {
                    "cpu_percent": system_metrics.cpu_percent,
                    "memory_percent": system_metrics.memory_percent,
                    "disk_usage_percent": system_metrics.disk_usage_percent,
                    "uptime_hours": system_metrics.uptime / 3600
                },
                "application": {
                    "request_count": app_metrics.request_count,
                    "error_count": app_metrics.error_count,
                    "average_response_time": app_metrics.average_response_time,
                    "cache_hit_rate": app_metrics.cache_hit_rate
                }
            }
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "service": "Modish Mix Store API",
                "version": "1.0.0"
            }
    
    # System metrics endpoint
    @app.get("/metrics")
    async def get_metrics():
        """Get detailed system and application metrics"""
        try:
            # Get system metrics summary
            system_summary = system_monitor.get_metrics_summary(hours=1)
            
            # Get application metrics
            app_metrics = await application_monitor.get_application_metrics()
            
            # Get cache statistics
            cache_stats = cache_manager.get_stats()
            
            return {
                "timestamp": time.time(),
                "system": system_summary,
                "application": {
                    "request_count": app_metrics.request_count,
                    "error_count": app_metrics.error_count,
                    "average_response_time": app_metrics.average_response_time,
                    "active_connections": app_metrics.active_connections,
                    "cache_hit_rate": app_metrics.cache_hit_rate
                },
                "cache": cache_stats,
                "database_pool": app_metrics.database_pool_stats
            }
        except Exception as e:
            logger.error(f"Metrics collection failed: {e}")
            return {"error": str(e)}
    
    # Detailed health check endpoint
    @app.get("/health/detailed")
    async def detailed_health_check():
        """Run comprehensive health checks"""
        try:
            health_results = await health_checker.run_health_checks()
            return health_results
        except Exception as e:
            logger.error(f"Detailed health check failed: {e}")
            return {"error": str(e)}
    
    # Root endpoint
    @app.get("/")
    async def root():
        return {
            "message": "Welcome to Modish Mix Store API",
            "version": "1.0.0",
            "docs": "/docs",
            "health": "/health",
            "metrics": "/metrics",
            "health_detailed": "/health/detailed"
        }
    
    return app

# Create application instance
app = create_application()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )
