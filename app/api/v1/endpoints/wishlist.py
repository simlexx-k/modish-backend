"""
Wishlist endpoints for Modish Mix Store Backend
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from app.db.database import get_db
from app.models.user import User
from app.schemas.wishlist import (
    WishlistCreate, WishlistUpdate, WishlistResponse, WishlistDetailResponse,
    WishlistItemCreate, WishlistItemResponse, WishlistListResponse
)
from app.services.wishlist_service import wishlist_service
from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger

router = APIRouter()
admin_router = APIRouter()
logger = get_logger(__name__)

# User wishlist endpoints
@router.post("/", response_model=WishlistResponse, status_code=status.HTTP_201_CREATED)
async def create_wishlist(
    wishlist_data: WishlistCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new wishlist"""
    try:
        wishlist = await wishlist_service.create_wishlist(db, current_user.id, wishlist_data)
        return wishlist
    except Exception as e:
        logger.error(f"Error creating wishlist: {e}")
        raise HTTPException(status_code=500, detail="Failed to create wishlist")

@router.get("/", response_model=List[WishlistResponse])
async def get_user_wishlists(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get all wishlists for the current user"""
    try:
        wishlists = await wishlist_service.get_user_wishlists(db, current_user.id)
        return wishlists
    except Exception as e:
        logger.error(f"Error getting wishlists: {e}")
        raise HTTPException(status_code=500, detail="Failed to get wishlists")

@router.post("/{wishlist_id}/items", response_model=WishlistItemResponse, status_code=status.HTTP_201_CREATED)
async def add_item_to_wishlist(
    wishlist_id: int,
    item_data: WishlistItemCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Add an item to a wishlist"""
    try:
        item = await wishlist_service.add_item_to_wishlist(db, wishlist_id, current_user.id, item_data)
        if not item:
            raise HTTPException(status_code=404, detail="Wishlist not found or access denied")
        return item
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding item to wishlist: {e}")
        raise HTTPException(status_code=500, detail="Failed to add item to wishlist")

# Admin endpoints
@admin_router.get("/analytics")
async def get_wishlist_analytics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get wishlist analytics (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # For now, return basic stats
        # TODO: Implement full analytics
        return {
            "message": "Wishlist analytics endpoint - implementation in progress",
            "status": "development"
        }
    except Exception as e:
        logger.error(f"Error getting wishlist analytics: {e}")
        raise HTTPException(status_code=500, detail="Failed to get analytics")
