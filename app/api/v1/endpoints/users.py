"""
User management endpoints for Modish Mix Store Backend
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from typing import List

from app.db.database import get_db
from app.models.user import User, UserPreferences, Address, UserRole
from app.schemas.user import (
    UserUpdate, UserResponse, UserPreferencesUpdate, UserPreferencesResponse,
    AddressCreate, AddressUpdate, AddressResponse, UserAdminUpdate
)
from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)

# Admin router for admin-only operations
admin_router = APIRouter()


async def _load_user_with_relations(db: AsyncSession, user_id: int) -> User | None:
    result = await db.execute(
        select(User)
        .options(
            selectinload(User.preferences),
            selectinload(User.addresses),
        )
        .where(User.id == user_id)
    )
    return result.scalar_one_or_none()

@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get current user profile with preferences and addresses eagerly loaded."""
    user = await _load_user_with_relations(db, current_user.id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user

@router.patch("/me", response_model=UserResponse)
async def update_current_user_profile(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update current user profile"""
    try:
        # Update user fields
        update_data = user_update.dict(exclude_unset=True)
        if update_data:
            await db.execute(
                update(User)
                .where(User.id == current_user.id)
                .values(**update_data)
            )
            await db.commit()
            
            logger.info(f"User profile updated: {current_user.email}")

        user = await _load_user_with_relations(db, current_user.id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        return user
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Profile update error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Profile update failed"
        )

@router.get("/me/preferences", response_model=UserPreferencesResponse)
async def get_current_user_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get current user preferences"""
    result = await db.execute(
        select(UserPreferences).where(UserPreferences.user_id == current_user.id)
    )
    preferences = result.scalar_one_or_none()
    
    if not preferences:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User preferences not found"
        )
    
    return preferences

@router.patch("/me/preferences", response_model=UserPreferencesResponse)
async def update_current_user_preferences(
    preferences_update: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update current user preferences"""
    try:
        result = await db.execute(
            select(UserPreferences).where(UserPreferences.user_id == current_user.id)
        )
        preferences = result.scalar_one_or_none()
        
        if not preferences:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User preferences not found"
            )
        
        # Update preferences
        update_data = preferences_update.dict(exclude_unset=True)
        if update_data:
            await db.execute(
                update(UserPreferences)
                .where(UserPreferences.id == preferences.id)
                .values(**update_data)
            )
            await db.commit()
            await db.refresh(preferences)
            
            logger.info(f"User preferences updated: {current_user.email}")
        
        return preferences
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Preferences update error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Preferences update failed"
        )

@router.get("/me/addresses", response_model=List[AddressResponse])
async def get_current_user_addresses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get current user addresses"""
    result = await db.execute(
        select(Address).where(Address.user_id == current_user.id)
    )
    addresses = result.scalars().all()
    return addresses

@router.post("/me/addresses", response_model=AddressResponse, status_code=status.HTTP_201_CREATED)
async def create_user_address(
    address_data: AddressCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new address for current user"""
    try:
        # If this is the first address, make it default
        if address_data.is_default:
            # Remove default from other addresses
            await db.execute(
                update(Address)
                .where(Address.user_id == current_user.id)
                .values(is_default=False)
            )
        
        new_address = Address(
            user_id=current_user.id,
            **address_data.dict()
        )
        
        db.add(new_address)
        await db.commit()
        await db.refresh(new_address)
        
        logger.info(f"New address created for user: {current_user.email}")
        return new_address
        
    except Exception as e:
        await db.rollback()
        logger.error(f"Address creation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Address creation failed"
        )

@router.patch("/me/addresses/{address_id}", response_model=AddressResponse)
async def update_user_address(
    address_id: int,
    address_update: AddressUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update a user address"""
    try:
        # Get address and verify ownership
        result = await db.execute(
            select(Address).where(
                Address.id == address_id,
                Address.user_id == current_user.id
            )
        )
        address = result.scalar_one_or_none()
        
        if not address:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Address not found"
            )
        
        # Handle default address logic
        if address_update.is_default:
            # Remove default from other addresses
            await db.execute(
                update(Address)
                .where(Address.user_id == current_user.id)
                .values(is_default=False)
            )
        
        # Update address
        update_data = address_update.dict(exclude_unset=True)
        if update_data:
            await db.execute(
                update(Address)
                .where(Address.id == address_id)
                .values(**update_data)
            )
            await db.commit()
            await db.refresh(address)
            
            logger.info(f"Address updated for user: {current_user.email}")
        
        return address
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Address update error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Address update failed"
        )

# Admin endpoints
@admin_router.get("/", response_model=List[UserResponse])
async def list_users(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List all users (admin only)"""
    if current_user.role not in [UserRole.ADMIN, UserRole.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    result = await db.execute(
        select(User)
        .options(
            selectinload(User.preferences),
            selectinload(User.addresses),
        )
        .offset(skip)
        .limit(limit)
    )
    users = result.scalars().all()
    return users

@admin_router.patch("/{user_id}", response_model=UserResponse)
async def update_user_admin(
    user_id: int,
    user_update: UserAdminUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update user (admin only)"""
    if current_user.role not in [UserRole.ADMIN, UserRole.MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    try:
        # Get user to update
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Update user
        update_data = user_update.dict(exclude_unset=True)
        if update_data:
            await db.execute(
                update(User)
                .where(User.id == user_id)
                .values(**update_data)
            )
            await db.commit()
            
            logger.info(f"User updated by admin: {user.email}")

        updated_user = await _load_user_with_relations(db, user_id)
        if not updated_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        return updated_user
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Admin user update error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="User update failed"
        )
