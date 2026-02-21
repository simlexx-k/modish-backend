"""
Review-related Pydantic schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from app.models.review import ReviewStatus

# Base schemas
class ReviewBase(BaseModel):
    """Base review schema"""
    rating: int = Field(..., ge=1, le=5, description="Rating from 1 to 5 stars")
    title: Optional[str] = Field(None, max_length=255, description="Review title")
    comment: Optional[str] = Field(None, description="Review comment")

# Create schemas
class ReviewCreate(ReviewBase):
    """Review creation schema"""
    product_id: int = Field(..., description="Product ID to review")
    order_id: Optional[int] = Field(None, description="Order ID for verified purchase")

class ReviewUpdate(BaseModel):
    """Review update schema"""
    rating: Optional[int] = Field(None, ge=1, le=5)
    title: Optional[str] = Field(None, max_length=255)
    comment: Optional[str] = None

class ReviewModeration(BaseModel):
    """Review moderation schema (admin only)"""
    status: ReviewStatus
    moderation_notes: Optional[str] = None

# Response schemas
class ReviewResponse(ReviewBase):
    """Review response schema"""
    id: int
    product_id: int
    user_id: int
    order_id: Optional[int]
    status: ReviewStatus
    is_verified_purchase: bool
    helpful_votes: int
    created_at: datetime
    updated_at: datetime
    moderated_at: Optional[datetime]
    
    # User info (without sensitive data)
    user_name: Optional[str] = None
    
    class Config:
        from_attributes = True

class ReviewWithProduct(ReviewResponse):
    """Review response with product information"""
    product_name: str
    product_slug: str
    product_price: Decimal
    product_currency: str

class ProductReviewSummary(BaseModel):
    """Product review summary for product listings"""
    total_reviews: int
    average_rating: float
    rating_distribution: dict[int, int]  # {1: count, 2: count, ...}
    verified_reviews_count: int

class ReviewListResponse(BaseModel):
    """Paginated review list response"""
    reviews: List[ReviewResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

# Admin schemas
class AdminReviewResponse(ReviewResponse):
    """Admin review response with moderation info"""
    moderated_by: Optional[int] = None
    moderation_notes: Optional[str] = None
    moderator_name: Optional[str] = None

# Validation schemas
class ReviewVote(BaseModel):
    """Review helpful vote schema"""
    is_helpful: bool = Field(..., description="Whether the vote is helpful or not")

# Analytics schemas
class ReviewAnalytics(BaseModel):
    """Review analytics for admin dashboard"""
    total_reviews: int
    pending_moderation: int
    approved_reviews: int
    rejected_reviews: int
    spam_reviews: int
    average_rating: float
    reviews_this_month: int
    verified_purchase_percentage: float
