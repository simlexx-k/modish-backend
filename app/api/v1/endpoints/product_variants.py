"""
Product Variants API endpoints for Modish Mix Store Backend
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_current_user, get_current_admin_user
from app.models.user import User
from app.services.product_variants_service import ProductVariantsService
from app.schemas.product_variants import (
    ProductVariantCreate, ProductVariantUpdate, ProductVariantResponse,
    VariantAttributeCreate, VariantAttributeUpdate, VariantAttributeResponse,
    VariantAttributeValueCreate, VariantAttributeValueUpdate, VariantAttributeValueResponse,
    ProductWithVariantsResponse, VariantSearchFilters, VariantAnalytics,
    VariantInventoryUpdate, VariantSelectionRequest, ProductVariantBulkCreate
)
from app.core.logging import get_logger

logger = get_logger(__name__)

# Public router for variant browsing and selection
router = APIRouter()

# Admin router for variant management
admin_router = APIRouter()

# ============================================================================
# PUBLIC ENDPOINTS
# ============================================================================

@router.get("/products/{product_id}/variants", response_model=List[ProductVariantResponse])
async def get_product_variants(
    product_id: int,
    include_inactive: bool = Query(False, description="Include inactive variants"),
    db: AsyncSession = Depends(get_db)
):
    """Get all variants for a specific product"""
    try:
        variants = await ProductVariantsService.get_product_variants(
            db, product_id, include_inactive
        )
        return variants
    except Exception as e:
        logger.error(f"Error getting product variants: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve product variants"
        )

@router.get("/variants/{variant_id}", response_model=ProductVariantResponse)
async def get_variant(
    variant_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific variant by ID"""
    try:
        variant = await ProductVariantsService.get_variant_by_id(db, variant_id)
        if not variant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Variant not found"
            )
        return variant
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting variant: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve variant"
        )

# ============================================================================
# ADMIN ENDPOINTS
# ============================================================================

@admin_router.post("/products/{product_id}/variants", response_model=ProductVariantResponse)
async def create_product_variant(
    product_id: int,
    variant_data: ProductVariantCreate,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Create a new product variant (Admin only)"""
    try:
        variant = await ProductVariantsService.create_product_variant(
            db, product_id, variant_data
        )
        return variant
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error creating product variant: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create product variant"
        )

@admin_router.get("/variants", response_model=List[ProductVariantResponse])
async def list_variants(
    filters: VariantSearchFilters = Depends(),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """List all variants with filters (Admin only)"""
    try:
        variants, total = await ProductVariantsService.search_variants(
            db, filters, skip, limit
        )
        return variants
    except Exception as e:
        logger.error(f"Error listing variants: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list variants"
        )

@admin_router.put("/variants/{variant_id}", response_model=ProductVariantResponse)
async def update_variant(
    variant_id: int,
    update_data: ProductVariantUpdate,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Update a product variant (Admin only)"""
    try:
        variant = await ProductVariantsService.update_variant(
            db, variant_id, update_data
        )
        if not variant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Variant not found"
            )
        return variant
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating variant: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update variant"
        )

@admin_router.delete("/variants/{variant_id}")
async def delete_variant(
    variant_id: int,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Delete a product variant (Admin only)"""
    try:
        success = await ProductVariantsService.delete_variant(db, variant_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Variant not found"
            )
        return {"message": "Variant deleted successfully"}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting variant: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete variant"
        )

@admin_router.get("/variants/analytics", response_model=VariantAnalytics)
async def get_variant_analytics(
    product_id: Optional[int] = Query(None, description="Filter by product ID"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Get variant analytics (Admin only)"""
    try:
        analytics = await ProductVariantsService.get_variant_analytics(db, product_id)
        return analytics
    except Exception as e:
        logger.error(f"Error getting variant analytics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve variant analytics"
        )
