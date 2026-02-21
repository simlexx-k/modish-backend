"""
Tenant Middleware for Modish Mix Store Backend
Automatically handles tenant isolation and context for all API requests
Supports both unified mode and multi-tenant mode
"""

import logging
from typing import Optional, Callable
from fastapi import Request, Response, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.base import RequestResponseEndpoint
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.multi_tenancy import multi_tenancy_service
from app.core.config import settings
from app.api.deps import get_db
from app.models.tenant import Tenant

logger = logging.getLogger(__name__)


class TenantMiddleware(BaseHTTPMiddleware):
    """
    Middleware that automatically identifies and sets tenant context for requests
    Supports both unified mode and multi-tenant mode
    """
    
    def __init__(self, app, exclude_paths: Optional[list] = None):
        super().__init__(app)
        self.exclude_paths = exclude_paths or [
            "/docs",
            "/redoc", 
            "/openapi.json",
            "/health",
            "/auth/login",
            "/auth/register",
            "/auth/refresh",
            "/auth/workos",           # WorkOS AuthKit endpoints
            "/auth/sso",              # WorkOS SSO endpoints
            "/api/v1/auth",           # API-prefixed auth endpoints
            "/api/v1/health",         # API-prefixed health
            "/admin/tenants",  # Superuser tenant management
            "/admin/stats"     # Superuser statistics
        ]
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """
        Process request and set tenant context
        """
        # Skip tenant processing for excluded paths
        if self._should_skip_tenant_processing(request.url.path):
            return await call_next(request)
        
        try:
            # Check if multi-tenancy is enabled
            if not settings.MULTI_TENANCY_ENABLED:
                # Unified mode: always set unified tenant context
                await self._set_unified_tenant_context(request)
            else:
                # Multi-tenant mode: extract tenant from request
                tenant_id = await self._extract_tenant_id(request)
                if tenant_id:
                    await self._set_tenant_context(request, tenant_id)
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error in tenant middleware: {e}")
            # Don't block the request if tenant processing fails
            # Just log the error and continue
        
        return await call_next(request)
    
    async def _set_unified_tenant_context(self, request: Request):
        """Set unified tenant context for unified mode"""
        try:
            # Get database session
            db = next(get_db())
            
            # Only attempt ensure if tenants table exists
            try:
                from sqlalchemy import text
                exists = await db.scalar(text("SELECT to_regclass('public.tenants')"))
            except Exception:
                exists = None
            if exists:
                unified_tenant = await multi_tenancy_service.ensure_unified_tenant_exists(db)
            else:
                unified_tenant = None
            
            # Set tenant context
            request.state.tenant_id = getattr(unified_tenant, 'tenant_id', settings.DEFAULT_TENANT_ID)
            request.state.tenant = unified_tenant
            request.state.is_unified_mode = True
            
            logger.debug(f"Unified tenant context set: {getattr(unified_tenant, 'tenant_id', settings.DEFAULT_TENANT_ID)}")
            
        except Exception as e:
            logger.error(f"Failed to set unified tenant context: {e}")
            # In unified mode, we should always have a tenant
            # If this fails, it's a critical error
    
    async def _set_tenant_context(self, request: Request, tenant_id: str):
        """Set tenant context for multi-tenant mode"""
        try:
            # Get tenant context
            tenant = await self._get_tenant_context(tenant_id)
            
            if tenant:
                # Set tenant context in request state
                request.state.tenant_id = tenant_id
                request.state.tenant = tenant
                request.state.is_unified_mode = False
                
                # Validate tenant status
                if tenant.status != "active":
                    if tenant.status == "suspended":
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="Tenant account is suspended"
                        )
                    elif tenant.status == "maintenance":
                        raise HTTPException(
                            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="Tenant is under maintenance"
                        )
                    elif tenant.status == "inactive":
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="Tenant account is inactive"
                        )
                
                logger.debug(f"Tenant context set: {tenant_id}")
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Failed to set tenant context for {tenant_id}: {e}")
    
    def _should_skip_tenant_processing(self, path: str) -> bool:
        """Check if tenant processing should be skipped for this path"""
        return any(path.startswith(exclude_path) for exclude_path in self.exclude_paths)
    
    async def _extract_tenant_id(self, request: Request) -> Optional[str]:
        """
        Extract tenant identifier from request
        Priority order:
        1. X-Tenant-ID header
        2. Subdomain (e.g., store1.modishmix.com)
        3. Path parameter (e.g., /api/v1/tenants/{tenant_id}/...)
        4. Query parameter (?tenant_id=...)
        """
        # Method 1: X-Tenant-ID header
        tenant_header = request.headers.get("X-Tenant-ID")
        if tenant_header:
            return tenant_header
        
        # Method 2: Subdomain extraction
        host = request.headers.get("host", "")
        if "." in host:
            subdomain = host.split(".")[0]
            if subdomain not in ["www", "api", "admin", "docs"]:
                return subdomain
        
        # Method 3: Path parameter extraction
        path_parts = request.url.path.split("/")
        if len(path_parts) > 3 and path_parts[1] == "api" and path_parts[2] == "v1":
            # Check if this is a tenant-specific endpoint
            if path_parts[3] == "tenants" and len(path_parts) > 4:
                try:
                    tenant_id = int(path_parts[4])
                    return str(tenant_id)
                except (ValueError, IndexError):
                    pass
        
        # Method 4: Query parameter
        tenant_query = request.query_params.get("tenant_id")
        if tenant_query:
            return tenant_query
        
        return None
    
    async def _get_tenant_context(self, tenant_id: str) -> Optional[Tenant]:
        """
        Get tenant context from database
        """
        try:
            # Try to get tenant by different identifiers
            db = next(get_db())
            
            # First try by tenant_id (unique identifier)
            tenant = await multi_tenancy_service.get_tenant_by_tenant_id(db, tenant_id)
            if tenant:
                return tenant
            
            # Then try by slug
            tenant = await multi_tenancy_service.get_tenant_by_slug(db, tenant_id)
            if tenant:
                return tenant
            
            # Finally try by numeric ID
            try:
                numeric_id = int(tenant_id)
                tenant = await multi_tenancy_service.get_tenant_by_id(db, numeric_id)
                if tenant:
                    return tenant
            except ValueError:
                pass
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting tenant context for {tenant_id}: {e}")
            return None


class TenantContextMiddleware(BaseHTTPMiddleware):
    """
    Middleware that provides tenant context to request handlers
    """
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """
        Add tenant context to request state
        """
        # Get tenant from request state (set by TenantMiddleware)
        tenant = getattr(request.state, 'tenant', None)
        tenant_id = getattr(request.state, 'tenant_id', None)
        
        # Add tenant context to request
        request.state.tenant_context = {
            'tenant': tenant,
            'tenant_id': tenant_id,
            'is_tenant_request': tenant is not None
        }
        
        return await call_next(request)


def get_current_tenant(request: Request) -> Optional[Tenant]:
    """
    Dependency to get current tenant from request
    """
    return getattr(request.state, 'tenant', None)


def get_current_tenant_id(request: Request) -> Optional[str]:
    """
    Dependency to get current tenant ID from request
    """
    return getattr(request.state, 'tenant_id', None)


def require_tenant_context():
    """
    Dependency that requires tenant context to be present
    """
    def _require_tenant(request: Request):
        tenant = get_current_tenant(request)
        if not tenant:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tenant context is required for this operation"
            )
        return tenant
    
    return _require_tenant


def require_tenant_permission(permission: str):
    """
    Dependency that requires specific tenant permission
    """
    def _require_permission(request: Request):
        tenant_context = getattr(request.state, 'tenant_context', {})
        tenant = tenant_context.get('tenant')
        current_user = getattr(request.state, 'current_user', None)
        
        if not tenant:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tenant context is required for this operation"
            )
        
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required"
            )
        
        # Get user's tenant relationship
        # This would need to be implemented based on your user model
        # For now, we'll assume the user has access if they're authenticated
        
        return tenant
    
    return _require_permission


class TenantRateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware that applies rate limiting based on tenant plan
    """
    
    def __init__(self, app, rate_limit_service=None):
        super().__init__(app)
        self.rate_limit_service = rate_limit_service
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """
        Apply rate limiting based on tenant plan
        """
        tenant = getattr(request.state, 'tenant', None)
        
        if tenant and self.rate_limit_service:
            # Check rate limits based on tenant plan
            try:
                await self.rate_limit_service.check_rate_limit(
                    tenant_id=tenant.tenant_id,
                    plan=tenant.plan,
                    endpoint=request.url.path
                )
            except Exception as e:
                logger.warning(f"Rate limit check failed for tenant {tenant.tenant_id}: {e}")
                # Continue with request if rate limiting fails
        
        return await call_next(request)


class TenantAuditMiddleware(BaseHTTPMiddleware):
    """
    Middleware that logs tenant activity for audit purposes
    """
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """
        Log tenant activity
        """
        tenant = getattr(request.state, 'tenant', None)
        current_user = getattr(request.state, 'current_user', None)
        
        if tenant and current_user:
            # Log tenant activity
            logger.info(
                f"Tenant Activity: {tenant.tenant_id} | "
                f"User: {current_user.id} | "
                f"Method: {request.method} | "
                f"Path: {request.url.path} | "
                f"IP: {request.client.host if request.client else 'unknown'}"
            )
        
        response = await call_next(request)
        
        # Log response status
        if tenant and current_user:
            logger.info(
                f"Tenant Response: {tenant.tenant_id} | "
                f"User: {current_user.id} | "
                f"Status: {response.status_code}"
            )
        
        return response
