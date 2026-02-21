"""
Product Media Pydantic schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from decimal import Decimal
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

# Base schemas
class ProductMediaBase(BaseModel):
    """Base product media schema"""
    media_type: MediaType = MediaType.IMAGE
    alt_text: Optional[str] = Field(None, max_length=255)
    caption: Optional[str] = None
    is_primary: bool = False
    sort_order: int = Field(0, ge=0)
    tags: Optional[List[str]] = Field(None, max_items=20)
    optimization_level: str = Field("standard", pattern=r'^(low|standard|high)$')

class MediaOptimizationProfileBase(BaseModel):
    """Base media optimization profile schema"""
    name: str = Field(..., max_length=100)
    description: Optional[str] = None
    max_width: Optional[int] = Field(None, gt=0)
    max_height: Optional[int] = Field(None, gt=0)
    quality: int = Field(85, ge=1, le=100)
    format: ImageFormat = ImageFormat.JPEG
    generate_thumbnails: bool = True
    thumbnail_sizes: Optional[Dict[str, List[int]]] = None
    strip_metadata: bool = True
    progressive_jpeg: bool = True
    webp_conversion: bool = False
    compression_level: int = Field(6, ge=0, le=9)

# Create schemas
class ProductMediaCreate(ProductMediaBase):
    """Product media creation schema"""
    product_id: int
    variant_id: Optional[int] = None
    original_filename: str = Field(..., max_length=255)
    file_size: int = Field(..., gt=0)
    mime_type: str = Field(..., max_length=100)

class MediaOptimizationProfileCreate(MediaOptimizationProfileBase):
    """Media optimization profile creation schema"""
    pass

class MediaUploadRequest(BaseModel):
    """Media upload request schema"""
    product_id: int
    variant_id: Optional[int] = None
    media_type: MediaType = MediaType.IMAGE
    alt_text: Optional[str] = Field(None, max_length=255)
    caption: Optional[str] = None
    is_primary: bool = False
    tags: Optional[List[str]] = Field(None, max_items=20)
    optimization_level: str = Field("standard", pattern=r'^(low|standard|high)$')

class BulkMediaUploadRequest(BaseModel):
    """Bulk media upload request schema"""
    product_id: int
    variant_id: Optional[int] = None
    media_items: List[MediaUploadRequest]

# Update schemas
class ProductMediaUpdate(BaseModel):
    """Product media update schema"""
    alt_text: Optional[str] = Field(None, max_length=255)
    caption: Optional[str] = None
    is_primary: Optional[bool] = None
    sort_order: Optional[int] = Field(None, ge=0)
    tags: Optional[List[str]] = Field(None, max_items=20)
    is_active: Optional[bool] = None
    optimization_level: Optional[str] = Field(None, pattern=r'^(low|standard|high)$')

class MediaOptimizationProfileUpdate(BaseModel):
    """Media optimization profile update schema"""
    name: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None
    max_width: Optional[int] = Field(None, gt=0)
    max_height: Optional[int] = Field(None, gt=0)
    quality: Optional[int] = Field(None, ge=1, le=100)
    format: Optional[ImageFormat] = None
    generate_thumbnails: Optional[bool] = None
    thumbnail_sizes: Optional[Dict[str, List[int]]] = None
    strip_metadata: Optional[bool] = None
    progressive_jpeg: Optional[bool] = None
    webp_conversion: Optional[bool] = None
    compression_level: Optional[int] = Field(None, ge=0, le=9)
    is_active: Optional[bool] = None

# Response schemas
class ProductMediaResponse(ProductMediaBase):
    """Product media response schema"""
    id: int
    product_id: int
    variant_id: Optional[int]
    url: Optional[str] = None
    original_filename: str
    stored_filename: str
    file_extension: str
    mime_type: str
    file_size: int
    dimensions: Optional[Dict[str, Any]]
    duration: Optional[int]
    image_format: Optional[ImageFormat]
    status: MediaStatus
    storage_path: str
    storage_provider: str
    has_thumbnails: bool
    thumbnail_paths: Optional[Dict[str, str]]
    media_metadata: Optional[Dict[str, Any]]
    views_count: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class MediaOptimizationProfileResponse(MediaOptimizationProfileBase):
    """Media optimization profile response schema"""
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

class MediaProcessingJobResponse(BaseModel):
    """Media processing job response schema"""
    id: int
    media_id: int
    job_type: str
    status: str
    priority: int
    attempts: int
    max_attempts: int
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

# Media analytics schemas
class MediaAnalytics(BaseModel):
    """Media analytics schema"""
    total_media: int
    total_images: int
    total_videos: int
    total_documents: int
    total_audio: int
    active_media: int
    processing_media: int
    failed_media: int
    total_storage_size: int  # In bytes
    average_file_size: float
    media_by_format: Dict[str, int]
    top_viewed_media: List[Dict[str, Any]]

class MediaUsageResponse(BaseModel):
    """Media usage response schema"""
    id: int
    media_id: int
    usage_type: str
    user_id: Optional[int]
    session_id: Optional[str]
    ip_address: Optional[str]
    user_agent: Optional[str]
    referrer: Optional[str]
    page_url: Optional[str]
    context: Optional[Dict[str, Any]]
    created_at: datetime
    
    class Config:
        from_attributes = True

# Search and filter schemas
class MediaSearchFilters(BaseModel):
    """Media search filters schema"""
    product_id: Optional[int] = None
    variant_id: Optional[int] = None
    media_type: Optional[MediaType] = None
    status: Optional[MediaStatus] = None
    is_primary: Optional[bool] = None
    is_active: Optional[bool] = None
    image_format: Optional[ImageFormat] = None
    min_file_size: Optional[int] = None
    max_file_size: Optional[int] = None
    has_thumbnails: Optional[bool] = None
    tags: Optional[List[str]] = None

# Upload response schemas
class MediaUploadResponse(BaseModel):
    """Media upload response schema"""
    media_id: int
    status: MediaStatus
    message: str
    upload_url: Optional[str] = None  # For presigned URLs
    processing_job_id: Optional[int] = None

class BulkMediaUploadResponse(BaseModel):
    """Bulk media upload response schema"""
    total_items: int
    successful_uploads: int
    failed_uploads: int
    media_items: List[MediaUploadResponse]
    errors: List[Dict[str, Any]]

# Thumbnail schemas
class ThumbnailGenerationRequest(BaseModel):
    """Thumbnail generation request schema"""
    media_id: int
    sizes: List[str] = Field(..., description="List of thumbnail sizes to generate")
    quality: int = Field(85, ge=1, le=100)
    format: ImageFormat = ImageFormat.JPEG

class ThumbnailResponse(BaseModel):
    """Thumbnail response schema"""
    size: str
    url: str
    width: int
    height: int
    file_size: int
    format: str

# Media processing schemas
class MediaProcessingRequest(BaseModel):
    """Media processing request schema"""
    media_id: int
    operations: List[str] = Field(..., description="List of processing operations")
    parameters: Optional[Dict[str, Any]] = None
    priority: int = Field(5, ge=1, le=10)

class MediaProcessingStatus(BaseModel):
    """Media processing status schema"""
    media_id: int
    job_id: int
    status: str
    progress: Optional[float] = Field(None, ge=0, le=100)
    estimated_completion: Optional[datetime] = None
    current_operation: Optional[str] = None
