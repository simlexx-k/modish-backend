"""
Coupon and discount endpoints for Modish Mix Store Backend
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional
from datetime import datetime
from decimal import Decimal

from app.db.database import get_db
from app.models.user import User
from app.models.coupon import Coupon, CouponUsage, DiscountRule
from app.schemas.coupon import (
    CouponCreate, CouponUpdate, CouponResponse, CouponUsageResponse,
    CouponValidationRequest, CouponValidationResponse, CouponApplicationRequest,
    CouponApplicationResponse, CouponAnalytics, CouponBulkCreate, CouponBulkCreateResponse,
    DiscountRuleResponse, CouponSearchFilters
)
from app.services.coupon_service import coupon_service
from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger

router = APIRouter()
admin_router = APIRouter()
logger = get_logger(__name__)

# User endpoints (authenticated)
@router.post("/validate", response_model=CouponValidationResponse)
async def validate_coupon(
    validation_request: CouponValidationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Validate a coupon code for use"""
    try:
        # Set user_id if not provided
        if not validation_request.user_id:
            validation_request.user_id = current_user.id
        
        result = await coupon_service.validate_coupon(db, validation_request)
        
        if result["is_valid"]:
            return CouponValidationResponse(
                is_valid=True,
                coupon=result["coupon"],
                discount_amount=result["discount_amount"],
                order_amount_after_discount=result["order_amount_after_discount"],
                warnings=result.get("warnings", [])
            )
        else:
            return CouponValidationResponse(
                is_valid=False,
                error_message=result["error_message"]
            )
            
    except Exception as e:
        logger.error(f"Error validating coupon: {e}")
        raise HTTPException(status_code=500, detail="Failed to validate coupon")

@router.post("/apply", response_model=CouponApplicationResponse)
async def apply_coupon(
    application_request: CouponApplicationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Apply a coupon to an order"""
    try:
        # Ensure user can only apply coupons to their own orders
        if application_request.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Can only apply coupons to your own orders")
        
        result = await coupon_service.apply_coupon(db, application_request)
        
        if result["success"]:
            return CouponApplicationResponse(
                success=True,
                coupon_usage=result["coupon_usage"],
                discount_amount=result["discount_amount"],
                order_amount_after_discount=result["order_amount_after_discount"]
            )
        else:
            return CouponApplicationResponse(
                success=False,
                error_message=result["error_message"]
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error applying coupon: {e}")
        raise HTTPException(status_code=500, detail="Failed to apply coupon")

@router.get("/my-usage", response_model=List[CouponUsageResponse])
async def get_my_coupon_usage(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get current user's coupon usage history"""
    try:
        # Build query
        query = select(CouponUsage).where(CouponUsage.user_id == current_user.id)
        query = query.order_by(CouponUsage.used_at.desc())
        
        # Apply pagination
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)
        
        result = await db.execute(query)
        usages = result.scalars().all()
        
        return usages
        
    except Exception as e:
        logger.error(f"Error getting coupon usage: {e}")
        raise HTTPException(status_code=500, detail="Failed to get coupon usage")

# Admin endpoints
@admin_router.post("/", response_model=CouponResponse)
async def create_coupon(
    coupon_data: CouponCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new coupon (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        coupon = await coupon_service.create_coupon(db, coupon_data, current_user.id)
        return coupon
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating coupon: {e}")
        raise HTTPException(status_code=500, detail="Failed to create coupon")

@admin_router.get("/", response_model=List[CouponResponse])
async def list_coupons(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[str] = Query(None),
    discount_type: Optional[str] = Query(None),
    search_term: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List all coupons with filters (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # Build query
        query = select(Coupon)
        
        # Apply filters
        if status_filter:
            query = query.where(Coupon.status == status_filter)
        if discount_type:
            query = query.where(Coupon.discount_type == discount_type)
        if search_term:
            query = query.where(
                or_(
                    Coupon.code.contains(search_term),
                    Coupon.name.contains(search_term),
                    Coupon.description.contains(search_term)
                )
            )
        
        query = query.order_by(Coupon.created_at.desc())
        
        # Apply pagination
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)
        
        result = await db.execute(query)
        coupons = result.scalars().all()
        
        return coupons
        
    except Exception as e:
        logger.error(f"Error listing coupons: {e}")
        raise HTTPException(status_code=500, detail="Failed to list coupons")

@admin_router.get("/{coupon_id}", response_model=CouponResponse)
async def get_coupon(
    coupon_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get coupon details (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        result = await db.execute(
            select(Coupon).where(Coupon.id == coupon_id)
        )
        coupon = result.scalar_one_or_none()
        
        if not coupon:
            raise HTTPException(status_code=404, detail="Coupon not found")
        
        return coupon
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting coupon: {e}")
        raise HTTPException(status_code=500, detail="Failed to get coupon")

@admin_router.put("/{coupon_id}", response_model=CouponResponse)
async def update_coupon(
    coupon_id: int,
    coupon_data: CouponUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update coupon (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # Get coupon
        result = await db.execute(
            select(Coupon).where(Coupon.id == coupon_id)
        )
        coupon = result.scalar_one_or_none()
        
        if not coupon:
            raise HTTPException(status_code=404, detail="Coupon not found")
        
        # Update fields
        update_data = coupon_data.dict(exclude_unset=True)
        
        # Convert lists to JSON strings
        if "applicable_products" in update_data:
            update_data["applicable_products"] = json.dumps(update_data["applicable_products"])
        if "applicable_categories" in update_data:
            update_data["applicable_categories"] = json.dumps(update_data["applicable_categories"])
        if "applicable_user_types" in update_data:
            update_data["applicable_user_types"] = json.dumps(update_data["applicable_user_types"])
        
        for field, value in update_data.items():
            setattr(coupon, field, value)
        
        coupon.updated_at = datetime.utcnow()
        
        await db.commit()
        await db.refresh(coupon)
        
        logger.info(f"Coupon {coupon_id} updated by admin {current_user.id}")
        return coupon
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error updating coupon: {e}")
        raise HTTPException(status_code=500, detail="Failed to update coupon")

@admin_router.delete("/{coupon_id}")
async def delete_coupon(
    coupon_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete coupon (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # Get coupon
        result = await db.execute(
            select(Coupon).where(Coupon.id == coupon_id)
        )
        coupon = result.scalar_one_or_none()
        
        if not coupon:
            raise HTTPException(status_code=404, detail="Coupon not found")
        
        # Check if coupon has been used
        usage_result = await db.execute(
            select(func.count(CouponUsage.id)).where(CouponUsage.coupon_id == coupon_id)
        )
        usage_count = usage_result.scalar()
        
        if usage_count > 0:
            raise HTTPException(
                status_code=400, 
                detail="Cannot delete coupon that has been used"
            )
        
        await db.delete(coupon)
        await db.commit()
        
        logger.info(f"Coupon {coupon_id} deleted by admin {current_user.id}")
        
        return {"success": True, "message": "Coupon deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error deleting coupon: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete coupon")

@admin_router.post("/bulk-create", response_model=CouponBulkCreateResponse)
async def bulk_create_coupons(
    bulk_data: CouponBulkCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Bulk create coupons (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        created_coupons = []
        errors = []
        
        # Get existing codes to avoid duplicates
        existing_result = await db.execute(select(Coupon.code))
        existing_codes = [row[0] for row in existing_result.fetchall()]
        
        for i in range(bulk_data.count):
            try:
                # Generate unique code
                code = await coupon_service.generate_coupon_code(
                    prefix=bulk_data.prefix,
                    length=8,
                    existing_codes=existing_codes
                )
                
                # Create coupon data
                coupon_data = CouponCreate(
                    **bulk_data.coupon_data.dict(),
                    code=code
                )
                
                # Create coupon
                coupon = await coupon_service.create_coupon(db, coupon_data, current_user.id)
                created_coupons.append(coupon)
                existing_codes.append(code)
                
            except Exception as e:
                errors.append(f"Coupon {i+1}: {str(e)}")
        
        return CouponBulkCreateResponse(
            success=len(created_coupons) > 0,
            created_count=len(created_coupons),
            coupons=created_coupons,
            errors=errors
        )
        
    except Exception as e:
        logger.error(f"Error bulk creating coupons: {e}")
        raise HTTPException(status_code=500, detail="Failed to bulk create coupons")

@admin_router.get("/analytics/overview", response_model=CouponAnalytics)
async def get_coupon_analytics(
    period_start: Optional[datetime] = Query(None),
    period_end: Optional[datetime] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get coupon analytics overview (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        analytics = await coupon_service.get_coupon_analytics(db, period_start, period_end)
        return analytics
        
    except Exception as e:
        logger.error(f"Error getting coupon analytics: {e}")
        raise HTTPException(status_code=500, detail="Failed to get coupon analytics")

@admin_router.get("/usage/history", response_model=List[CouponUsageResponse])
async def get_coupon_usage_history(
    coupon_id: Optional[int] = Query(None),
    user_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get coupon usage history (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # Build query
        query = select(CouponUsage)
        
        if coupon_id:
            query = query.where(CouponUsage.coupon_id == coupon_id)
        if user_id:
            query = query.where(CouponUsage.user_id == user_id)
        
        query = query.order_by(CouponUsage.used_at.desc())
        
        # Apply pagination
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size)
        
        result = await db.execute(query)
        usages = result.scalars().all()
        
        return usages
        
    except Exception as e:
        logger.error(f"Error getting coupon usage history: {e}")
        raise HTTPException(status_code=500, detail="Failed to get coupon usage history")

@admin_router.post("/generate-code")
async def generate_coupon_code(
    prefix: str = Query("COUPON", max_length=20),
    length: int = Query(8, ge=4, le=20),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Generate a unique coupon code (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # Get existing codes
        existing_result = await db.execute(select(Coupon.code))
        existing_codes = [row[0] for row in existing_result.fetchall()]
        
        # Generate code
        code = await coupon_service.generate_coupon_code(prefix, length, existing_codes)
        
        return {"code": code}
        
    except Exception as e:
        logger.error(f"Error generating coupon code: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate coupon code")

# Import json for the update_coupon function
import json
