"""
Wishlist service for Modish Mix Store Backend
"""

from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.models.wishlist import Wishlist, WishlistItem
from app.models.product import Product
from app.schemas.wishlist import WishlistCreate, WishlistUpdate, WishlistItemCreate
from app.core.logging import get_logger

logger = get_logger(__name__)

class WishlistService:
    """Service for managing user wishlists"""
    
    async def create_wishlist(self, db: AsyncSession, user_id: int, wishlist_data: WishlistCreate) -> Wishlist:
        """Create a new wishlist for a user"""
        try:
            # If this is the first wishlist, make it default
            existing_wishlists = await self.get_user_wishlists(db, user_id)
            is_default = len(existing_wishlists) == 0
            
            wishlist = Wishlist(
                user_id=user_id,
                name=wishlist_data.name,
                description=wishlist_data.description,
                is_public=wishlist_data.is_public,
                is_default=is_default
            )
            
            db.add(wishlist)
            await db.commit()
            await db.refresh(wishlist)
            
            logger.info(f"Created wishlist {wishlist.id} for user {user_id}")
            return wishlist
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error creating wishlist for user {user_id}: {e}")
            raise
    
    async def get_user_wishlists(self, db: AsyncSession, user_id: int) -> List[Wishlist]:
        """Get all wishlists for a user"""
        try:
            query = select(Wishlist).where(Wishlist.user_id == user_id)
            result = await db.execute(query)
            wishlists = result.scalars().all()
            
            # Add item count to each wishlist
            for wishlist in wishlists:
                item_count_query = select(func.count(WishlistItem.id)).where(WishlistItem.wishlist_id == wishlist.id)
                item_count_result = await db.execute(item_count_query)
                wishlist.item_count = item_count_result.scalar() or 0
            
            return wishlists
            
        except Exception as e:
            logger.error(f"Error getting wishlists for user {user_id}: {e}")
            raise
    
    async def add_item_to_wishlist(self, db: AsyncSession, wishlist_id: int, user_id: int, item_data: WishlistItemCreate) -> Optional[WishlistItem]:
        """Add an item to a wishlist"""
        try:
            # Verify wishlist ownership
            wishlist_query = select(Wishlist).where(Wishlist.id == wishlist_id, Wishlist.user_id == user_id)
            wishlist_result = await db.execute(wishlist_query)
            wishlist = wishlist_result.scalar_one_or_none()
            
            if not wishlist:
                return None
            
            # Check if product already exists in wishlist
            existing_item_query = select(WishlistItem).where(
                WishlistItem.wishlist_id == wishlist_id,
                WishlistItem.product_id == item_data.product_id
            )
            existing_item_result = await db.execute(existing_item_query)
            existing_item = existing_item_result.scalar_one_or_none()
            
            if existing_item:
                # Update existing item
                existing_item.notes = item_data.notes or existing_item.notes
                existing_item.priority = item_data.priority
                
                await db.commit()
                await db.refresh(existing_item)
                return existing_item
            
            # Create new wishlist item
            wishlist_item = WishlistItem(
                wishlist_id=wishlist_id,
                product_id=item_data.product_id,
                notes=item_data.notes,
                priority=item_data.priority
            )
            
            db.add(wishlist_item)
            await db.commit()
            await db.refresh(wishlist_item)
            
            logger.info(f"Added item to wishlist {wishlist_id} for user {user_id}")
            return wishlist_item
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error adding item to wishlist: {e}")
            raise

# Global wishlist service instance
wishlist_service = WishlistService()
