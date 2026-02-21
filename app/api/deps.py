"""
Dependencies for API endpoints
"""

from typing import Generator, Optional
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from jose import jwt, JWTError
from datetime import datetime

from app.db.session import get_async_session
from app.models.user import User
from app.core.config import settings
from app.core.logging import get_logger
from app.core.multi_tenancy import multi_tenancy_service
from app.models.tenant import Tenant

logger = get_logger(__name__)

# Security scheme
security = HTTPBearer(auto_error=False)

async def get_db() -> Generator[AsyncSession, None, None]:
    """Get database session"""
    async for session in get_async_session():
        yield session

async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> User:
    """Get current authenticated user from JWT token"""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    try:
        # Decode JWT token
        payload = jwt.decode(
            credentials.credentials,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        
        user_id: int = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )
        
        # Check token expiration
        exp = payload.get("exp")
        if exp and datetime.utcfromtimestamp(exp) < datetime.utcnow():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token expired"
            )
        
        # Get user from database
        # For now, return a placeholder user object
        # In production, you would query the database
        user = User(
            id=user_id,
            email=payload.get("email", "user@example.com"),
            is_active=True,
            is_admin=payload.get("is_admin", False)
        )
        
        return user
        
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )
    except Exception as e:
        logger.error(f"Error in get_current_user: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication error"
        )

async def get_current_admin_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Get current admin user"""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user

async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> Optional[User]:
    """Get current user if authenticated, otherwise return None"""
    if not credentials:
        return None
    
    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None

async def get_current_tenant(
    request: Request,
    db: AsyncSession = Depends(get_db)
) -> Optional[Tenant]:
    """
    Get current tenant context
    In unified mode: returns unified tenant
    In multi-tenant mode: returns tenant from request context
    """
    if not settings.MULTI_TENANCY_ENABLED:
        # Unified mode: always return unified tenant
        return await multi_tenancy_service.get_unified_tenant(db)
    
    # Multi-tenant mode: get from request context
    tenant = getattr(request.state, 'tenant', None)
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant context is required for this operation"
        )
    return tenant

async def get_current_tenant_id(
    request: Request,
    db: AsyncSession = Depends(get_db)
) -> str:
    """
    Get current tenant ID
    In unified mode: returns unified tenant ID
    In multi-tenant mode: returns tenant ID from request context
    """
    if not settings.MULTI_TENANCY_ENABLED:
        # Unified mode: always return unified tenant ID
        unified_tenant = await multi_tenancy_service.get_unified_tenant(db)
        return unified_tenant.tenant_id if unified_tenant else settings.DEFAULT_TENANT_ID
    
    # Multi-tenant mode: get from request context
    tenant_id = getattr(request.state, 'tenant_id', None)
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant context is required for this operation"
        )
    return tenant_id

def require_tenant_context():
    """
    Dependency that requires tenant context to be present
    Works in both unified and multi-tenant modes
    """
    async def _require_tenant(
        request: Request,
        db: AsyncSession = Depends(get_db)
    ):
        if not settings.MULTI_TENANCY_ENABLED:
            # Unified mode: always return unified tenant
            return await multi_tenancy_service.get_unified_tenant(db)
        
        # Multi-tenant mode: require tenant context
        tenant = getattr(request.state, 'tenant', None)
        if not tenant:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tenant context is required for this operation"
            )
        return tenant
    
    return _require_tenant
