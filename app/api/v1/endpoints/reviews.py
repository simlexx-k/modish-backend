"""
Review endpoints for Modish Mix Store Backend
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import selectinload
from typing import List, Optional
from datetime import datetime, timedelta

from app.db.database import get_db
from app.models.review import Review, ReviewStatus
from app.models.product import Product
from app.models.user import User
from app.models.order import Order
from app.schemas.review import (
    ReviewCreate, ReviewUpdate, ReviewResponse, ReviewModeration,
    ProductReviewSummary, ReviewListResponse, AdminReviewResponse,
    ReviewVote, ReviewAnalytics
)
from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger

router = APIRouter()
admin_router = APIRouter()
logger = get_logger(__name__)

# Helper functions
async def verify_purchase(user_id: int, product_id: int, db: AsyncSession) -> bool:
    """Verify if user has purchased the product"""
    result = await db.execute(
        select(Order).where(
            and_(
                Order.user_id == user_id,
                Order.status.in_(["paid", "fulfilled", "delivered"]),
                Order.items.any(product_id=product_id)
            )
        )
    )
    return result.scalar_one_or_none() is not None

async def get_review_with_user(review_id: int, db: AsyncSession) -> Review:
    """Get review with user information"""
    result = await db.execute(
        select(Review).options(selectinload(Review.user)).where(Review.id == review_id)
    )
    review = result.scalar_one_or_none()
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return review

# Public endpoints
@router.get("/products/{product_id}/reviews", response_model=ReviewListResponse)
async def get_product_reviews(
    product_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[ReviewStatus] = Query(ReviewStatus.APPROVED),
    db: AsyncSession = Depends(get_db)
):
    """Get reviews for a specific product"""
    # Verify product exists
    product_result = await db.execute(select(Product).where(Product.id == product_id))
    if not product_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Product not found")
    
    # Build query
    query = select(Review).where(
        and_(
            Review.product_id == product_id,
            Review.status == status_filter
        )
    ).order_by(Review.created_at.desc())
    
    # Get total count
    count_query = select(func.count(Review.id)).where(
        and_(
            Review.product_id == product_id,
            Review.status == status_filter
        )
    )
    total_result = await db.execute(count_query)
    total = total_result.scalar()
    
    # Apply pagination
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)
    
    # Execute query
    result = await db.execute(query)
    reviews = result.scalars().all()
    
    # Calculate total pages
    total_pages = (total + page_size - 1) // page_size
    
    return ReviewListResponse(
        reviews=reviews,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages
    )

@router.get("/products/{product_id}/reviews/summary", response_model=ProductReviewSummary)
async def get_product_review_summary(
    product_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get review summary for a product"""
    # Verify product exists
    product_result = await db.execute(select(Product).where(Product.id == product_id))
    if not product_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Product not found")
    
    # Get approved reviews only
    reviews_query = select(Review).where(
        and_(
            Review.product_id == product_id,
            Review.status == ReviewStatus.APPROVED
        )
    )
    result = await db.execute(reviews_query)
    reviews = result.scalars().all()
    
    if not reviews:
        return ProductReviewSummary(
            total_reviews=0,
            average_rating=0.0,
            rating_distribution={1: 0, 2: 0, 3: 0, 4: 0, 5: 0},
            verified_reviews_count=0
        )
    
    # Calculate summary
    total_reviews = len(reviews)
    total_rating = sum(review.rating for review in reviews)
    average_rating = round(total_rating / total_reviews, 1)
    
    # Rating distribution
    rating_distribution = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for review in reviews:
        rating_distribution[review.rating] += 1
    
    verified_reviews_count = sum(1 for review in reviews if review.is_verified_purchase)
    
    return ProductReviewSummary(
        total_reviews=total_reviews,
        average_rating=average_rating,
        rating_distribution=rating_distribution,
        verified_reviews_count=verified_reviews_count
    )

# User endpoints (authenticated)
@router.post("/products/{product_id}/reviews", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
async def create_review(
    product_id: int,
    review_data: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Create a new review for a product"""
    # Verify product exists
    product_result = await db.execute(select(Product).where(Product.id == product_id))
    if not product_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Product not found")
    
    # Check if user already reviewed this product
    existing_review = await db.execute(
        select(Review).where(
            and_(
                Review.product_id == product_id,
                Review.user_id == current_user.id
            )
        )
    )
    if existing_review.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="You have already reviewed this product")
    
    # Verify purchase if order_id is provided
    is_verified = False
    if review_data.order_id:
        order_result = await db.execute(
            select(Order).where(
                and_(
                    Order.id == review_data.order_id,
                    Order.user_id == current_user.id,
                    Order.status.in_(["paid", "fulfilled", "delivered"])
                )
            )
        )
        if order_result.scalar_one_or_none():
            is_verified = True
        else:
            raise HTTPException(status_code=400, detail="Invalid order ID or order not completed")
    
    # Create review
    new_review = Review(
        product_id=product_id,
        user_id=current_user.id,
        order_id=review_data.order_id,
        rating=review_data.rating,
        title=review_data.title,
        comment=review_data.comment,
        is_verified_purchase=is_verified,
        status=ReviewStatus.PENDING
    )
    
    db.add(new_review)
    await db.commit()
    await db.refresh(new_review)
    
    logger.info(f"New review created by user {current_user.id} for product {product_id}")
    
    # Add user name for response
    new_review.user_name = current_user.full_name
    
    return new_review

@router.get("/me/reviews", response_model=List[ReviewResponse])
async def get_user_reviews(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get current user's reviews"""
    result = await db.execute(
        select(Review).where(Review.user_id == current_user.id).order_by(Review.created_at.desc())
    )
    reviews = result.scalars().all()
    
    # Add user names
    for review in reviews:
        review.user_name = current_user.full_name
    
    return reviews

@router.patch("/me/reviews/{review_id}", response_model=ReviewResponse)
async def update_user_review(
    review_id: int,
    review_data: ReviewUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Update user's own review"""
    review = await get_review_with_user(review_id, db)
    
    # Check ownership
    if review.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only update your own reviews")
    
    # Check if review can be updated
    if review.status != ReviewStatus.PENDING:
        raise HTTPException(status_code=400, detail="Only pending reviews can be updated")
    
    # Update review
    for field, value in review_data.dict(exclude_unset=True).items():
        setattr(review, field, value)
    
    review.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(review)
    
    # Add user name for response
    review.user_name = current_user.full_name
    
    logger.info(f"Review {review_id} updated by user {current_user.id}")
    
    return review

@router.delete("/me/reviews/{review_id}")
async def delete_user_review(
    review_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Delete user's own review"""
    review = await get_review_with_user(review_id, db)
    
    # Check ownership
    if review.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only delete your own reviews")
    
    # Check if review can be deleted
    if review.status != ReviewStatus.PENDING:
        raise HTTPException(status_code=400, detail="Only pending reviews can be deleted")
    
    await db.delete(review)
    await db.commit()
    
    logger.info(f"Review {review_id} deleted by user {current_user.id}")
    
    return {"message": "Review deleted successfully"}

# Admin endpoints
@admin_router.get("/reviews", response_model=List[AdminReviewResponse])
async def get_all_reviews(
    status_filter: Optional[ReviewStatus] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get all reviews for moderation (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    # Build query
    query = select(Review).options(selectinload(Review.user))
    
    if status_filter:
        query = query.where(Review.status == status_filter)
    
    query = query.order_by(Review.created_at.desc())
    
    # Apply pagination
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)
    
    result = await db.execute(query)
    reviews = result.scalars().all()
    
    # Add user names
    for review in reviews:
        review.user_name = review.user.full_name if review.user else None
        review.moderator_name = review.moderator.full_name if review.moderator else None
    
    return reviews

@admin_router.patch("/reviews/{review_id}/moderate", response_model=AdminReviewResponse)
async def moderate_review(
    review_id: int,
    moderation_data: ReviewModeration,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Moderate a review (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    review = await get_review_with_user(review_id, db)
    
    # Update review status
    review.status = moderation_data.status
    review.moderation_notes = moderation_data.moderation_notes
    review.moderated_by = current_user.id
    review.moderated_at = datetime.utcnow()
    review.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(review)
    
    # Add user names for response
    review.user_name = review.user.full_name if review.user else None
    review.moderator_name = current_user.full_name
    
    logger.info(f"Review {review_id} moderated by {current_user.id} to status {moderation_data.status}")
    
    return review

@admin_router.get("/reviews/analytics", response_model=ReviewAnalytics)
async def get_review_analytics(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get review analytics for admin dashboard"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    # Get total counts
    total_result = await db.execute(select(func.count(Review.id)))
    total_reviews = total_result.scalar()
    
    pending_result = await db.execute(
        select(func.count(Review.id)).where(Review.status == ReviewStatus.PENDING)
    )
    pending_moderation = pending_result.scalar()
    
    approved_result = await db.execute(
        select(func.count(Review.id)).where(Review.status == ReviewStatus.APPROVED)
    )
    approved_reviews = approved_result.scalar()
    
    rejected_result = await db.execute(
        select(func.count(Review.id)).where(Review.status == ReviewStatus.REJECTED)
    )
    rejected_reviews = rejected_result.scalar()
    
    spam_result = await db.execute(
        select(func.count(Review.id)).where(Review.status == ReviewStatus.SPAM)
    )
    spam_reviews = spam_result.scalar()
    
    # Get average rating
    avg_result = await db.execute(
        select(func.avg(Review.rating)).where(Review.status == ReviewStatus.APPROVED)
    )
    average_rating = round(avg_result.scalar() or 0, 1)
    
    # Get reviews this month
    month_ago = datetime.utcnow() - timedelta(days=30)
    month_result = await db.execute(
        select(func.count(Review.id)).where(Review.created_at >= month_ago)
    )
    reviews_this_month = month_result.scalar()
    
    # Get verified purchase percentage
    verified_result = await db.execute(
        select(func.count(Review.id)).where(Review.is_verified_purchase == True)
    )
    verified_count = verified_result.scalar()
    verified_percentage = round((verified_count / total_reviews * 100) if total_reviews > 0 else 0, 1)
    
    return ReviewAnalytics(
        total_reviews=total_reviews,
        pending_moderation=pending_moderation,
        approved_reviews=approved_reviews,
        rejected_reviews=rejected_reviews,
        spam_reviews=spam_reviews,
        average_rating=average_rating,
        reviews_this_month=reviews_this_month,
        verified_purchase_percentage=verified_percentage
    )
