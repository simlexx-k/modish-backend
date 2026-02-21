"""
Health Check API Endpoints
Provides comprehensive health monitoring and system status
"""

from typing import Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
import os
import time
from dataclasses import asdict

from app.core.logging import get_logger
from app.api.deps import get_current_admin_user
from app.models.user import User

# Conditional imports for production features
production_monitoring = None
production_db_manager = None

try:
    if os.getenv("ENVIRONMENT") in ["production", "staging"]:
        from app.core.production_monitoring import production_monitoring
        from app.db.production_manager import production_db_manager
except ImportError:
    # Production modules not available in development
    pass

logger = get_logger(__name__)

router = APIRouter()

@router.get("/health", response_model=Dict[str, Any])
async def health_check():
    """
    Basic health check endpoint
    Returns simple health status for load balancers and monitoring
    """
    try:
        if production_monitoring:
            timestamp = production_monitoring.start_time
        else:
            timestamp = int(time.time())
            
        return {
            "status": "healthy",
            "service": "Modish Mix Store Backend",
            "version": "1.0.0",
            "timestamp": timestamp,
            "environment": os.getenv("ENVIRONMENT", "development")
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Health check failed"
        )

@router.get("/health/detailed", response_model=Dict[str, Any])
async def detailed_health_check():
    """
    Detailed health check endpoint
    Returns comprehensive system health status
    """
    try:
        if not production_monitoring:
            return {
                "status": "development_mode",
                "message": "Detailed health monitoring not available in development mode",
                "timestamp": int(time.time()),
                "environment": "development"
            }
            
        health_status = await production_monitoring.get_system_health()
        return health_status
    except Exception as e:
        logger.error(f"Detailed health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Detailed health check failed"
        )

@router.get("/health/database", response_model=Dict[str, Any])
async def database_health_check():
    """
    Database-specific health check
    Returns database connection and performance status
    """
    try:
        if not production_db_manager:
            return {
                "status": "development_mode",
                "message": "Production database monitoring not available in development mode",
                "timestamp": int(time.time()),
                "environment": "development"
            }
            
        db_health = await production_db_manager.health_check()
        return db_health
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database health check failed"
        )

@router.get("/health/services", response_model=Dict[str, Any])
async def services_health_check():
    """
    External services health check
    Returns status of Redis, Elasticsearch, MinIO, M-Pesa, Stripe
    """
    try:
        if not production_monitoring:
            return {
                "status": "development_mode",
                "message": "Services monitoring not available in development mode",
                "timestamp": int(time.time()),
                "environment": "development"
            }
            
        services_health = await production_monitoring._check_all_services()
        return {
            "status": "success",
            "services": {name: asdict(service) for name, service in services_health.items()},
            "timestamp": production_monitoring.start_time
        }
    except Exception as e:
        logger.error(f"Services health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Services health check failed"
        )

@router.get("/health/system", response_model=Dict[str, Any])
async def system_health_check():
    """
    System metrics health check
    Returns CPU, memory, disk, and network usage
    """
    try:
        if not production_monitoring:
            return {
                "status": "development_mode",
                "message": "System monitoring not available in development mode",
                "timestamp": int(time.time()),
                "environment": "development"
            }
            
        system_metrics = await production_monitoring._get_system_metrics()
        return asdict(system_metrics)
    except Exception as e:
        logger.error(f"System health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="System health check failed"
        )

@router.get("/health/application", response_model=Dict[str, Any])
async def application_health_check():
    """
    Application metrics health check
    Returns request count, error rate, response times
    """
    try:
        if not production_monitoring:
            return {
                "status": "development_mode",
                "message": "Application monitoring not available in development mode",
                "timestamp": int(time.time()),
                "environment": "development"
            }
            
        app_metrics = production_monitoring._get_application_metrics()
        return asdict(app_metrics)
    except Exception as e:
        logger.error(f"Application health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Application health check failed"
        )

@router.get("/health/metrics", response_model=List[Dict[str, Any]])
async def get_metrics_history(
    hours: int = 24,
    current_admin_user: User = Depends(get_current_admin_user)
):
    """
    Get metrics history for monitoring and analysis
    Admin access required
    """
    try:
        if not production_monitoring:
            return [{
                "status": "development_mode",
                "message": "Metrics history not available in development mode",
                "timestamp": int(time.time()),
                "environment": "development"
            }]
            
        metrics_history = await production_monitoring.get_metrics_history(hours)
        return metrics_history
    except Exception as e:
        logger.error(f"Failed to get metrics history: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get metrics history"
        )

@router.get("/health/system-info", response_model=Dict[str, Any])
async def get_system_info(
    current_admin_user: User = Depends(get_current_admin_user)
):
    """
    Get detailed system information
    Admin access required
    """
    try:
        if not production_monitoring:
            return {
                "status": "development_mode",
                "message": "System info not available in development mode",
                "timestamp": int(time.time()),
                "environment": "development"
            }
            
        system_info = await production_monitoring.get_system_info()
        return system_info
    except Exception as e:
        logger.error(f"Failed to get system info: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get system info"
        )

@router.post("/health/cleanup", response_model=Dict[str, Any])
async def cleanup_old_metrics(
    days: int = 7,
    current_admin_user: User = Depends(get_current_admin_user)
):
    """
    Clean up old metrics data
    Admin access required
    """
    try:
        if not production_monitoring:
            return {
                "status": "development_mode",
                "message": "Metrics cleanup not available in development mode",
                "timestamp": int(time.time()),
                "environment": "development"
            }
            
        await production_monitoring.cleanup_old_metrics(days)
        return {
            "status": "success",
            "message": f"Cleaned up metrics older than {days} days",
            "timestamp": production_monitoring.start_time
        }
    except Exception as e:
        logger.error(f"Failed to cleanup old metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to cleanup old metrics"
        )

@router.get("/health/readiness", response_model=Dict[str, Any])
async def readiness_check():
    """
    Readiness check for Kubernetes and container orchestration
    Returns whether the application is ready to receive traffic
    """
    try:
        if not production_monitoring or not production_db_manager:
            # In development mode, just check basic connectivity
            return {
                "ready": True,
                "status": "ready",
                "timestamp": int(time.time()),
                "environment": "development",
                "checks": {
                    "database": "development_mode",
                    "memory": "development_mode",
                    "disk": "development_mode"
                }
            }
        
        # Check database connectivity
        db_health = await production_db_manager.health_check()
        
        # Check basic system resources
        system_metrics = await production_monitoring._get_system_metrics()
        
        # Determine readiness
        is_ready = (
            db_health.get("status") == "healthy" and
            system_metrics.memory_percent < 90 and
            system_metrics.disk_percent < 90
        )
        
        readiness_status = {
            "ready": is_ready,
            "status": "ready" if is_ready else "not_ready",
            "timestamp": production_monitoring.start_time,
            "checks": {
                "database": db_health.get("status") == "healthy",
                "memory": system_metrics.memory_percent < 90,
                "disk": system_metrics.disk_percent < 90
            }
        }
        
        if not is_ready:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=readiness_status
            )
        
        return readiness_status
        
    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "ready": False,
                "status": "error",
                "message": str(e),
                "timestamp": int(time.time()) if not production_monitoring else production_monitoring.start_time
            }
        )

@router.get("/health/liveness", response_model=Dict[str, Any])
async def liveness_check():
    """
    Liveness check for Kubernetes and container orchestration
    Returns whether the application is alive and running
    """
    try:
        if not production_monitoring:
            # In development mode, just return basic liveness
            return {
                "alive": True,
                "status": "alive",
                "timestamp": int(time.time()),
                "uptime_seconds": 0,
                "environment": "development"
            }
        
        # Simple check that the application is responding
        return {
            "alive": True,
            "status": "alive",
            "timestamp": production_monitoring.start_time,
            "uptime_seconds": int(time.time() - production_monitoring.start_time)
        }
    except Exception as e:
        logger.error(f"Liveness check failed: {e}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "alive": False,
                "status": "dead",
                "message": str(e),
                "timestamp": int(time.time()) if not production_monitoring else production_monitoring.start_time
            }
        )


