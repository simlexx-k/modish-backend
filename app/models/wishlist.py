"""
Wishlist models for Modish Mix Store Backend
"""

from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey, Text, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base

class Wishlist(Base):
    """Wishlist model"""
    __tablename__ = "wishlists"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(100), nullable=False, default="My Wishlist")
    description = Column(Text)
    is_public = Column(Boolean, default=False)
    is_default = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="wishlists")
    items = relationship("WishlistItem", back_populates="wishlist", cascade="all, delete-orphan")

class WishlistItem(Base):
    """Wishlist item model"""
    __tablename__ = "wishlist_items"
    
    id = Column(Integer, primary_key=True, index=True)
    wishlist_id = Column(Integer, ForeignKey("wishlists.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    added_at = Column(DateTime(timezone=True), server_default=func.now())
    notes = Column(Text)  # User notes about the item
    priority = Column(String(20), default="medium")  # low, medium, high
    is_available = Column(Boolean, default=True)  # Track if product is still available
    
    # Relationships
    wishlist = relationship("Wishlist", back_populates="items")
    product = relationship("Product")

# Create indexes for better performance
Index('idx_wishlists_user', Wishlist.user_id)
Index('idx_wishlists_default', Wishlist.user_id, Wishlist.is_default)
Index('idx_wishlist_items_wishlist', WishlistItem.wishlist_id)
Index('idx_wishlist_items_product', WishlistItem.product_id)
Index('idx_wishlist_items_added', WishlistItem.added_at)
