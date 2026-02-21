"""
Multi-Tenancy API Endpoints for Modish Mix Store Backend
Provides tenant management, configuration, and user management APIs
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, get_current_admin_user
from app.core.multi_tenancy import multi_tenancy_service
from app.core.config import settings
from app.schemas.tenant import (
    TenantCreate, TenantUpdate, TenantResponse, TenantListResponse,
    TenantConfigurationUpdate, TenantConfigurationResponse,
    TenantUserCreate, TenantUserUpdate, TenantUserResponse,
    TenantStatusUpdate, TenantPlanUpdate, TenantOperationResponse,
    TenantStatsResponse
)
from app.models.user import User
from app.core.errors import ModishMixException

router = APIRouter()


@router.get("/status", response_model=dict)
async def get_multi_tenancy_status(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get multi-tenancy status and current tenant information"""
    try:
        # Check if multi-tenancy is enabled
        is_enabled = settings.MULTI_TENANCY_ENABLED
        
        if is_enabled:
            # Multi-tenant mode
            return {
                "multi_tenancy_enabled": True,
                "mode": "multi_tenant",
                "message": "Multi-tenancy is active"
            }
        else:
            # Unified mode
            unified_tenant = await multi_tenancy_service.get_unified_tenant(db)
            return {
                "multi_tenancy_enabled": False,
                "mode": "unified",
                "message": "Running in unified mode",
                "unified_tenant": {
                    "id": unified_tenant.id if unified_tenant else None,
                    "tenant_id": unified_tenant.tenant_id if unified_tenant else settings.DEFAULT_TENANT_ID,
                    "name": unified_tenant.name if unified_tenant else settings.DEFAULT_TENANT_NAME,
                    "status": unified_tenant.status if unified_tenant else "unknown"
                } if unified_tenant else None
            }
            
    except Exception as e:
        logger.error(f"Failed to get multi-tenancy status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get multi-tenancy status"
        )


@router.post("/", response_model=TenantResponse, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    tenant_data: TenantCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new tenant/store instance
    """
    try:
        # Check if user already owns a tenant
        existing_tenant = await multi_tenancy_service.get_tenant_by_slug(db, tenant_data.slug)
        if existing_tenant:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A tenant with this slug already exists"
            )
        
        tenant = await multi_tenancy_service.create_tenant(db, tenant_data)
        return tenant
    except ModishMixException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create tenant")


@router.get("/", response_model=TenantListResponse)
async def list_tenants(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Number of records to return"),
    status: Optional[str] = Query(None, description="Filter by tenant status"),
    plan: Optional[str] = Query(None, description="Filter by subscription plan"),
    country: Optional[str] = Query(None, description="Filter by country"),
    county: Optional[str] = Query(None, description="Filter by county"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)  # Only admin users can list all tenants
):
    """
    List all tenants with filtering and pagination (Admin only)
    """
    try:
        tenants, total = await multi_tenancy_service.list_tenants(
            db, skip=skip, limit=limit, 
            status=status, plan=plan, country=country, county=county
        )
        
        total_pages = (total + limit - 1) // limit
        
        return TenantListResponse(
            tenants=tenants,
            total=total,
            page=skip // limit + 1,
            page_size=limit,
            total_pages=total_pages
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to list tenants")


@router.get("/my-tenant", response_model=TenantResponse)
async def get_my_tenant(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get the current user's tenant information
    """
    try:
        # Get tenant through user relationship
        tenant_user = await multi_tenancy_service.get_tenant_users(db, current_user.id)
        if not tenant_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User is not associated with any tenant"
            )
        
        tenant = await multi_tenancy_service.get_tenant_by_id(db, tenant_user[0].tenant_id)
        if not tenant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
        
        return tenant
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to get tenant")


@router.get("/{tenant_id}", response_model=TenantResponse)
async def get_tenant(
    tenant_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get tenant by ID (must be a member of the tenant)
    """
    try:
        # Check if user has access to this tenant
        tenant_users = await multi_tenancy_service.get_tenant_users(db, tenant_id)
        user_has_access = any(tu.user_id == current_user.id for tu in tenant_users)
        
        if not user_has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this tenant"
            )
        
        tenant = await multi_tenancy_service.get_tenant_by_id(db, tenant_id)
        if not tenant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
        
        return tenant
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to get tenant")


@router.put("/{tenant_id}", response_model=TenantResponse)
async def update_tenant(
    tenant_id: int,
    tenant_update: TenantUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update tenant information (must be owner or admin)
    """
    try:
        # Check if user has permission to update this tenant
        tenant_users = await multi_tenancy_service.get_tenant_users(db, tenant_id)
        user_tenant = next((tu for tu in tenant_users if tu.user_id == current_user.id), None)
        
        if not user_tenant or not user_tenant.can_manage_users:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to update tenant"
            )
        
        tenant = await multi_tenancy_service.update_tenant(db, tenant_id, tenant_update)
        if not tenant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
        
        return tenant
    except HTTPException:
        raise
    except ModishMixException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update tenant")


@router.patch("/{tenant_id}/status", response_model=TenantResponse)
async def update_tenant_status(
    tenant_id: int,
    status_update: TenantStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)  # Only admin users can change tenant status
):
    """
    Update tenant status (Admin only)
    """
    try:
        tenant = await multi_tenancy_service.update_tenant_status(db, tenant_id, status_update)
        if not tenant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
        
        return tenant
    except HTTPException:
        raise
    except ModishMixException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update tenant status")


@router.patch("/{tenant_id}/plan", response_model=TenantResponse)
async def update_tenant_plan(
    tenant_id: int,
    plan_update: TenantPlanUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)  # Only admin users can change tenant plans
):
    """
    Update tenant subscription plan (Admin only)
    """
    try:
        tenant = await multi_tenancy_service.update_tenant_plan(db, tenant_id, plan_update)
        if not tenant:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
        
        return tenant
    except HTTPException:
        raise
    except ModishMixException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update tenant plan")


@router.delete("/{tenant_id}", response_model=TenantOperationResponse)
async def delete_tenant(
    tenant_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)  # Only admin users can delete tenants
):
    """
    Delete tenant (Admin only)
    """
    try:
        success = await multi_tenancy_service.delete_tenant(db, tenant_id)
        if not success:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
        
        return TenantOperationResponse(
            success=True,
            message="Tenant deleted successfully",
            tenant_id=str(tenant_id)
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to delete tenant")


# Tenant Configuration Endpoints
@router.get("/{tenant_id}/configuration", response_model=TenantConfigurationResponse)
async def get_tenant_configuration(
    tenant_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get tenant configuration (must be a member of the tenant)
    """
    try:
        # Check if user has access to this tenant
        tenant_users = await multi_tenancy_service.get_tenant_users(db, tenant_id)
        user_has_access = any(tu.user_id == current_user.id for tu in tenant_users)
        
        if not user_has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this tenant"
            )
        
        config = await multi_tenancy_service.get_tenant_configuration(db, tenant_id)
        if not config:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant configuration not found")
        
        return config
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to get tenant configuration")


@router.put("/{tenant_id}/configuration", response_model=TenantConfigurationResponse)
async def update_tenant_configuration(
    tenant_id: int,
    config_update: TenantConfigurationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update tenant configuration (must be owner or admin)
    """
    try:
        # Check if user has permission to update this tenant
        tenant_users = await multi_tenancy_service.get_tenant_users(db, tenant_id)
        user_tenant = next((tu for tu in tenant_users if tu.user_id == current_user.id), None)
        
        if not user_tenant or not user_tenant.can_manage_users:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to update tenant configuration"
            )
        
        config = await multi_tenancy_service.update_tenant_configuration(
            db, tenant_id, config_update
        )
        if not config:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant configuration not found")
        
        return config
    except HTTPException:
        raise
    except ModishMixException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update tenant configuration")


# Tenant User Management Endpoints
@router.get("/{tenant_id}/users", response_model=List[TenantUserResponse])
async def get_tenant_users(
    tenant_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get all users for a specific tenant (must be a member of the tenant)
    """
    try:
        # Check if user has access to this tenant
        tenant_users = await multi_tenancy_service.get_tenant_users(db, tenant_id)
        user_has_access = any(tu.user_id == current_user.id for tu in tenant_users)
        
        if not user_has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this tenant"
            )
        
        users = await multi_tenancy_service.get_tenant_users(db, tenant_id)
        return users
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to get tenant users")


@router.post("/{tenant_id}/users", response_model=TenantUserResponse, status_code=status.HTTP_201_CREATED)
async def add_user_to_tenant(
    tenant_id: int,
    user_data: TenantUserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Add user to tenant (must be owner or admin)
    """
    try:
        # Ensure the user is being added to the correct tenant
        user_data.tenant_id = tenant_id
        
        # Check if current user has permission to add users
        tenant_users = await multi_tenancy_service.get_tenant_users(db, tenant_id)
        user_tenant = next((tu for tu in tenant_users if tu.user_id == current_user.id), None)
        
        if not user_tenant or not user_tenant.can_manage_users:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to add users to tenant"
            )
        
        tenant_user = await multi_tenancy_service.add_user_to_tenant(db, user_data)
        return tenant_user
    except HTTPException:
        raise
    except ModishMixException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to add user to tenant")


@router.put("/{tenant_id}/users/{user_id}", response_model=TenantUserResponse)
async def update_tenant_user(
    tenant_id: int,
    user_id: int,
    user_update: TenantUserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update tenant user relationship (must be owner or admin)
    """
    try:
        # Check if current user has permission to update users
        tenant_users = await multi_tenancy_service.get_tenant_users(db, tenant_id)
        user_tenant = next((tu for tu in tenant_users if tu.user_id == current_user.id), None)
        
        if not user_tenant or not user_tenant.can_manage_users:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to update tenant users"
            )
        
        tenant_user = await multi_tenancy_service.update_tenant_user(
            db, tenant_id, user_id, user_update
        )
        if not tenant_user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant user not found")
        
        return tenant_user
    except HTTPException:
        raise
    except ModishMixException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update tenant user")


@router.delete("/{tenant_id}/users/{user_id}", response_model=TenantOperationResponse)
async def remove_user_from_tenant(
    tenant_id: int,
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Remove user from tenant (must be owner or admin)
    """
    try:
        # Check if current user has permission to remove users
        tenant_users = await multi_tenancy_service.get_tenant_users(db, tenant_id)
        user_tenant = next((tu for tu in tenant_users if tu.user_id == current_user.id), None)
        
        if not user_tenant or not user_tenant.can_manage_users:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions to remove users from tenant"
            )
        
        success = await multi_tenancy_service.remove_user_from_tenant(db, tenant_id, user_id)
        if not success:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant user not found")
        
        return TenantOperationResponse(
            success=True,
            message="User removed from tenant successfully",
            tenant_id=str(tenant_id)
        )
    except HTTPException:
        raise
    except ModishMixException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to remove tenant user")


# Admin/Statistics Endpoints
@router.get("/stats/overview", response_model=TenantStatsResponse)
async def get_tenant_statistics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)  # Only admin users can view statistics
):
    """
    Get overall tenant statistics (Admin only)
    """
    try:
        stats = await multi_tenancy_service.get_tenant_statistics(db)
        return stats
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to get tenant statistics")


@router.get("/{tenant_id}/limits", response_model=dict)
async def check_tenant_limits(
    tenant_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Check tenant plan limits and current usage
    """
    try:
        # Check if user has access to this tenant
        tenant_users = await multi_tenancy_service.get_tenant_users(db, tenant_id)
        user_has_access = any(tu.user_id == current_user.id for tu in tenant_users)
        
        if not user_has_access:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this tenant"
            )
        
        limits = await multi_tenancy_service.check_tenant_limits(db, tenant_id)
        return limits
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to check tenant limits")
