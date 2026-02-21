"""
Review model for Modish Mix Store Backend
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, CheckConstraint, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
import enum

class ReviewStatus(str, enum.Enum):
    """Review status enumeration"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SPAM = "spam"

class Review(Base):
    """Review model"""
    __tablename__ = "reviews"
    
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True)  # For verified purchase
    
    # Review content
    rating = Column(Integer, CheckConstraint("rating >= 1 AND rating <= 5"), nullable=False)
    title = Column(String(255))
    comment = Column(Text)
    
    # Moderation
    status = Column(String(20), default=ReviewStatus.PENDING, nullable=False)
    moderated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    moderation_notes = Column(Text)
    
    # Metadata
    is_verified_purchase = Column(Boolean, default=False)
    helpful_votes = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    moderated_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    product = relationship("Product", back_populates="reviews")
    user = relationship("User", foreign_keys=[user_id], back_populates="reviews")
    order = relationship("Order", foreign_keys=[order_id])
    moderator = relationship("User", foreign_keys=[moderated_by])
    
    # Constraints
    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="check_rating_range"),
        CheckConstraint("status IN ('pending', 'approved', 'rejected', 'spam')", name="check_review_status"),
    )

# Create indexes for better performance
Index('idx_reviews_product', Review.product_id)
Index('idx_reviews_user', Review.user_id)
Index('idx_reviews_status', Review.status)
Index('idx_reviews_rating', Review.rating)
Index('idx_reviews_verified', Review.is_verified_purchase)
Index('idx_reviews_created', Review.created_at)
Index('idx_reviews_product_status', Review.product_id, Review.status)
Index('idx_reviews_user_product', Review.user_id, Review.product_id, unique=True)
