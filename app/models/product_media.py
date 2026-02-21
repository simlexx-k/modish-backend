"""
Product Media models for Modish Mix Store Backend
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, Index, Enum, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
import enum

class MediaType(str, enum.Enum):
    """Media type enumeration"""
    IMAGE = "image"
    VIDEO = "video"
    DOCUMENT = "document"
    AUDIO = "audio"

class ImageFormat(str, enum.Enum):
    """Image format enumeration"""
    JPEG = "jpeg"
    PNG = "png"
    WEBP = "webp"
    GIF = "gif"
    AVIF = "avif"

class MediaStatus(str, enum.Enum):
    """Media status enumeration"""
    UPLOADING = "uploading"
    PROCESSING = "processing"
    ACTIVE = "active"
    INACTIVE = "inactive"
    FAILED = "failed"
    DELETED = "deleted"

class ProductMedia(Base):
    """Product media model"""
    __tablename__ = "product_media"
    
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    variant_id = Column(Integer, ForeignKey("product_variants.id"))  # Optional: for variant-specific media
    
    # Media information
    media_type = Column(Enum(MediaType), default=MediaType.IMAGE)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False, unique=True, index=True)
    file_extension = Column(String(10), nullable=False)
    mime_type = Column(String(100), nullable=False)
    
    # File details
    file_size = Column(Integer, nullable=False)  # Size in bytes
    dimensions = Column(JSON)  # {"width": 1920, "height": 1080} for images/videos
    duration = Column(Integer)  # Duration in seconds for videos/audio
    
    # Image-specific fields
    image_format = Column(Enum(ImageFormat))  # For images only
    is_primary = Column(Boolean, default=False)  # Primary image for product
    alt_text = Column(String(255))  # Alt text for accessibility
    caption = Column(Text)  # Image caption/description
    
    # Processing and optimization
    status = Column(Enum(MediaStatus), default=MediaStatus.UPLOADING)
    processing_metadata = Column(JSON)  # Processing details, errors, etc.
    optimization_level = Column(String(50), default="standard")  # low, standard, high
    
    # Storage information
    storage_path = Column(String(500), nullable=False)  # Full storage path
    storage_provider = Column(String(50), default="local")  # local, s3, minio, etc.
    bucket_name = Column(String(100))  # For cloud storage
    region = Column(String(50))  # For cloud storage
    
    # Thumbnails and variants
    has_thumbnails = Column(Boolean, default=False)
    thumbnail_paths = Column(JSON)  # {"small": "path", "medium": "path", "large": "path"}
    
    # Metadata
    tags = Column(JSON)  # Array of tags for organization
    media_metadata = Column(JSON)  # Additional metadata (EXIF, etc.)
    
    # Status and tracking
    is_active = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    views_count = Column(Integer, default=0)  # View/download count
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    product = relationship("Product", back_populates="media")
    variant = relationship("ProductVariant", back_populates="media")

class MediaProcessingJob(Base):
    """Media processing job model for background tasks"""
    __tablename__ = "media_processing_jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    media_id = Column(Integer, ForeignKey("product_media.id"), nullable=False)
    job_type = Column(String(100), nullable=False)  # resize, optimize, generate_thumbnails, etc.
    status = Column(String(50), default="pending")  # pending, processing, completed, failed
    
    # Job details
    parameters = Column(JSON)  # Job-specific parameters
    priority = Column(Integer, default=5)  # 1-10, higher is more important
    attempts = Column(Integer, default=0)
    max_attempts = Column(Integer, default=3)
    
    # Processing results
    result = Column(JSON)  # Processing results or error details
    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    
    # Error handling
    error_message = Column(Text)
    error_traceback = Column(Text)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    media = relationship("ProductMedia")

class MediaOptimizationProfile(Base):
    """Media optimization profile model for different use cases"""
    __tablename__ = "media_optimization_profiles"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)
    description = Column(Text)
    
    # Image optimization settings
    max_width = Column(Integer)
    max_height = Column(Integer)
    quality = Column(Integer, default=85)  # JPEG quality 1-100
    format = Column(Enum(ImageFormat), default=ImageFormat.JPEG)
    
    # Thumbnail settings
    generate_thumbnails = Column(Boolean, default=True)
    thumbnail_sizes = Column(JSON)  # {"small": [150, 150], "medium": [300, 300]}
    
    # Processing options
    strip_metadata = Column(Boolean, default=True)  # Remove EXIF data
    progressive_jpeg = Column(Boolean, default=True)  # Progressive JPEG
    webp_conversion = Column(Boolean, default=False)  # Convert to WebP
    
    # Storage settings
    compression_level = Column(Integer, default=6)  # PNG compression 0-9
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class MediaUsage(Base):
    """Media usage tracking model"""
    __tablename__ = "media_usage"
    
    id = Column(Integer, primary_key=True, index=True)
    media_id = Column(Integer, ForeignKey("product_media.id"), nullable=False)
    usage_type = Column(String(50), nullable=False)  # view, download, share, etc.
    user_id = Column(Integer, ForeignKey("users.id"))  # Optional: for authenticated users
    session_id = Column(String(100))  # For anonymous users
    
    # Usage details
    ip_address = Column(String(45))  # IPv4 or IPv6
    user_agent = Column(Text)
    referrer = Column(String(500))
    
    # Context
    page_url = Column(String(500))
    context = Column(JSON)  # Additional context data
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    media = relationship("ProductMedia")
    user = relationship("User")

# Create indexes for better performance
Index('idx_product_media_product', ProductMedia.product_id)
Index('idx_product_media_variant', ProductMedia.variant_id)
Index('idx_product_media_status', ProductMedia.status)
Index('idx_product_media_type', ProductMedia.media_type)
Index('idx_product_media_primary', ProductMedia.is_primary)
Index('idx_product_media_stored_filename', ProductMedia.stored_filename)
Index('idx_media_processing_jobs_media', MediaProcessingJob.media_id)
Index('idx_media_processing_jobs_status', MediaProcessingJob.status)
Index('idx_media_usage_media', MediaUsage.media_id)
Index('idx_media_usage_user', MediaUsage.user_id)
Index('idx_media_usage_type', MediaUsage.usage_type)
