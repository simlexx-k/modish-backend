"""
Product Media service for Modish Mix Store Backend
"""

import os
import re
import uuid
import hashlib
from typing import List, Dict, Any, Optional, Tuple, BinaryIO
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, desc
from sqlalchemy.orm import selectinload
from datetime import datetime
import logging
import mimetypes
from pathlib import Path

from app.services.storage_service import StorageService, StorageConfig

from app.models.product_media import (
    ProductMedia, MediaProcessingJob, MediaOptimizationProfile, MediaUsage,
    MediaType, ImageFormat, MediaStatus
)
from app.models.product import Product
from app.models.product_variants import ProductVariant
from app.schemas.product_media import (
    ProductMediaCreate, MediaOptimizationProfileCreate, MediaUploadRequest,
    ProductMediaUpdate, MediaOptimizationProfileUpdate, MediaSearchFilters,
    MediaAnalytics, ThumbnailGenerationRequest, MediaProcessingRequest
)

logger = logging.getLogger(__name__)

class ProductMediaService:
    """Service for managing product media"""
    
    # Default storage settings
    # Prefix used for object keys in the bucket
    DEFAULT_OBJECT_PREFIX = "products"
    DEFAULT_THUMBNAIL_SIZES = {
        "small": [150, 150],
        "medium": [300, 300],
        "large": [600, 600],
        "xl": [1200, 1200]
    }
    
    @staticmethod
    def generate_stored_filename(original_filename: str, product_id: int) -> str:
        """Generate unique stored filename"""
        # Create hash from product_id and original filename
        hash_input = f"{product_id}_{original_filename}_{uuid.uuid4()}"
        file_hash = hashlib.md5(hash_input.encode()).hexdigest()[:12]
        
        # Get file extension
        file_ext = Path(original_filename).suffix.lower()
        
        # Generate stored filename: product_{id}_{hash}{ext}
        return f"product_{product_id}_{file_hash}{file_ext}"
    
    @staticmethod
    def get_file_extension(filename: str) -> str:
        """Extract file extension from filename"""
        return Path(filename).suffix.lower().lstrip('.')
    
    @staticmethod
    def get_mime_type(filename: str) -> str:
        """Get MIME type from filename"""
        mime_type, _ = mimetypes.guess_type(filename)
        return mime_type or 'application/octet-stream'
    
    @staticmethod
    def get_image_format(file_extension: str) -> Optional[ImageFormat]:
        """Get image format from file extension"""
        extension_map = {
            '.jpg': ImageFormat.JPEG,
            '.png': ImageFormat.PNG,
            '.webp': ImageFormat.WEBP,
            '.gif': ImageFormat.GIF,
            '.avif': ImageFormat.AVIF
        }
        return extension_map.get(file_extension.lower())

    @staticmethod
    async def _attach_media_urls(media_items: List[ProductMedia]) -> None:
        """Populate public/presigned URLs on ORM objects for serialization."""
        if not media_items:
            return
        for media in media_items:
            media.url = ProductMediaService._build_media_delivery_url(media)

    @staticmethod
    def _build_media_delivery_url(media: ProductMedia) -> Optional[str]:
        """Return the public URL clients should use to fetch the media."""
        object_path = getattr(media, "storage_path", None) or ""

        # Remote providers already have a resolvable URL.
        if media.storage_provider == "remote" and object_path.startswith("http"):
            return object_path

        # For local/minio storage, expose the backend serve endpoint.
        path = f"/product-media/media/{media.id}/serve"
        base_url = os.getenv("PUBLIC_API_BASE_URL") or os.getenv("BACKEND_BASE_URL")
        if base_url:
            base = base_url.rstrip("/")
            if not re.search(r"/api/v\d+$", base, re.IGNORECASE):
                base = f"{base}/api/v1"
            return f"{base}{path}"
        return path

    @staticmethod
    def resolve_object_key(media: ProductMedia) -> Optional[str]:
        """Ensure we have the full object key, appending filename if needed."""
        object_key = getattr(media, "storage_path", None) or ""
        stored_filename = getattr(media, "stored_filename", "") or ""

        if media.storage_provider == "remote" and object_key.startswith("http"):
            return None

        if stored_filename and object_key and not object_key.endswith(stored_filename):
            object_key = "/".join([object_key.rstrip("/"), stored_filename])
        elif not object_key and stored_filename:
            object_key = ProductMediaService.generate_object_key(media.product_id, stored_filename)

        return object_key or None
    
    @staticmethod
    async def create_media_record(
        db: AsyncSession,
        media_data: ProductMediaCreate,
        stored_filename: str,
        storage_path: str
    ) -> ProductMedia:
        """Create a new media record in the database"""
        try:
            # Get file extension and MIME type
            file_extension = ProductMediaService.get_file_extension(media_data.original_filename)
            mime_type = ProductMediaService.get_mime_type(media_data.original_filename)
            
            # Get image format if applicable
            image_format = None
            if media_data.media_type == MediaType.IMAGE:
                image_format = ProductMediaService.get_image_format(file_extension)
            
            # Create media record
            media = ProductMedia(
                product_id=media_data.product_id,
                variant_id=media_data.variant_id,
                media_type=media_data.media_type,
                original_filename=media_data.original_filename,
                stored_filename=stored_filename,
                file_extension=file_extension,
                mime_type=mime_type,
                file_size=media_data.file_size,
                image_format=image_format,
                alt_text=media_data.alt_text,
                caption=media_data.caption,
                is_primary=media_data.is_primary,
                sort_order=media_data.sort_order,
                tags=media_data.tags,
                optimization_level=media_data.optimization_level,
                storage_path=storage_path,
                storage_provider="minio",
                bucket_name=StorageConfig().bucket,
                status=MediaStatus.UPLOADING
            )
            
            # If this is primary, unset other primary images for this product
            if media.is_primary:
                await ProductMediaService._unset_other_primary_images(db, media.product_id, media.variant_id)
            
            db.add(media)
            await db.commit()
            await db.refresh(media)
            await ProductMediaService._attach_media_urls([media])
            
            logger.info(f"Created media record {media.id} for product {media.product_id}")
            return media
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error creating media record: {e}")
            raise
    
    @staticmethod
    async def _unset_other_primary_images(
        db: AsyncSession,
        product_id: int,
        variant_id: Optional[int] = None
    ):
        """Unset other primary images for the same product/variant"""
        try:
            query = select(ProductMedia).where(
                and_(
                    ProductMedia.product_id == product_id,
                    ProductMedia.is_primary == True,
                    ProductMedia.is_active == True
                )
            )
            
            if variant_id:
                query = query.where(ProductMedia.variant_id == variant_id)
            else:
                query = query.where(ProductMedia.variant_id.is_(None))
            
            existing_primary = await db.execute(query)
            existing_primary = existing_primary.scalars().all()
            
            for primary_media in existing_primary:
                primary_media.is_primary = False
            
            if existing_primary:
                await db.commit()
                logger.info(f"Unset {len(existing_primary)} other primary images")
                
        except Exception as e:
            logger.error(f"Error unsetting other primary images: {e}")
            raise
    
    @staticmethod
    async def get_product_media(
        db: AsyncSession,
        product_id: int,
        variant_id: Optional[int] = None,
        include_inactive: bool = False
    ) -> List[ProductMedia]:
        """Get all media for a product"""
        query = select(ProductMedia).where(ProductMedia.product_id == product_id)
        
        if variant_id is not None:
            query = query.where(ProductMedia.variant_id == variant_id)
        else:
            query = query.where(ProductMedia.variant_id.is_(None))
        
        if not include_inactive:
            query = query.where(ProductMedia.is_active == True)
        
        query = query.order_by(ProductMedia.sort_order, ProductMedia.is_primary.desc(), ProductMedia.created_at)
        
        result = await db.execute(query)
        media_list = result.scalars().all()
        await ProductMediaService._attach_media_urls(media_list)
        return media_list
    
    @staticmethod
    async def get_media_by_id(
        db: AsyncSession,
        media_id: int
    ) -> Optional[ProductMedia]:
        """Get media by ID"""
        result = await db.execute(
            select(ProductMedia).where(ProductMedia.id == media_id)
        )
        media = result.scalar_one_or_none()
        if media:
            await ProductMediaService._attach_media_urls([media])
        return media
    
    @staticmethod
    async def update_media(
        db: AsyncSession,
        media_id: int,
        update_data: ProductMediaUpdate
    ) -> Optional[ProductMedia]:
        """Update a media record"""
        try:
            media = await ProductMediaService.get_media_by_id(db, media_id)
            if not media:
                return None
            
            # Update fields
            update_dict = update_data.dict(exclude_unset=True)
            for field, value in update_dict.items():
                setattr(media, field, value)
            
            # Handle primary image changes
            if 'is_primary' in update_dict and update_dict['is_primary']:
                await ProductMediaService._unset_other_primary_images(
                    db, media.product_id, media.variant_id
                )
            
            await db.commit()
            await db.refresh(media)
            await ProductMediaService._attach_media_urls([media])
            
            logger.info(f"Updated media {media_id}")
            return media
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error updating media {media_id}: {e}")
            raise
    
    @staticmethod
    async def delete_media(
        db: AsyncSession,
        media_id: int
    ) -> bool:
        """Delete a media record"""
        try:
            media = await ProductMediaService.get_media_by_id(db, media_id)
            if not media:
                return False
            
            # Check if media has been used in orders (basic check)
            # In a real implementation, you might want to check for actual usage
            
            # Soft delete by setting status to deleted
            media.status = MediaStatus.DELETED
            media.is_active = False
            
            await db.commit()
            
            logger.info(f"Deleted media {media_id}")
            return True
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error deleting media {media_id}: {e}")
            raise
    
    @staticmethod
    async def search_media(
        db: AsyncSession,
        filters: MediaSearchFilters,
        skip: int = 0,
        limit: int = 100
    ) -> Tuple[List[ProductMedia], int]:
        """Search media with filters"""
        query = select(ProductMedia)
        count_query = select(func.count(ProductMedia.id))
        
        # Apply filters
        conditions = []
        if filters.product_id:
            conditions.append(ProductMedia.product_id == filters.product_id)
        if filters.variant_id:
            conditions.append(ProductMedia.variant_id == filters.variant_id)
        if filters.media_type:
            conditions.append(ProductMedia.media_type == filters.media_type)
        if filters.status:
            conditions.append(ProductMedia.status == filters.status)
        if filters.is_primary is not None:
            conditions.append(ProductMedia.is_primary == filters.is_primary)
        if filters.is_active is not None:
            conditions.append(ProductMedia.is_active == filters.is_active)
        if filters.image_format:
            conditions.append(ProductMedia.image_format == filters.image_format)
        if filters.min_file_size is not None:
            conditions.append(ProductMedia.file_size >= filters.min_file_size)
        if filters.max_file_size is not None:
            conditions.append(ProductMedia.file_size <= filters.max_file_size)
        if filters.has_thumbnails is not None:
            conditions.append(ProductMedia.has_thumbnails == filters.has_thumbnails)
        if filters.tags:
            # Search for media with any of the specified tags
            tag_conditions = []
            for tag in filters.tags:
                tag_conditions.append(ProductMedia.tags.contains([tag]))
            if tag_conditions:
                conditions.append(or_(*tag_conditions))
        
        if conditions:
            query = query.where(and_(*conditions))
            count_query = count_query.where(and_(*conditions))
        
        # Get total count
        total = await db.execute(count_query)
        total = total.scalar()
        
        # Get paginated results
        query = query.offset(skip).limit(limit).order_by(
            desc(ProductMedia.is_primary),
            ProductMedia.sort_order,
            desc(ProductMedia.created_at)
        )
        result = await db.execute(query)
        media = result.scalars().all()
        await ProductMediaService._attach_media_urls(media)
        
        return media, total
    
    @staticmethod
    async def get_media_analytics(
        db: AsyncSession,
        product_id: Optional[int] = None
    ) -> MediaAnalytics:
        """Get media analytics"""
        try:
            # Base query
            base_query = select(ProductMedia)
            if product_id:
                base_query = base_query.where(ProductMedia.product_id == product_id)
            
            # Total counts by type
            total_result = await db.execute(select(func.count(ProductMedia.id)).select_from(base_query.subquery()))
            total_media = total_result.scalar()
            
            images_result = await db.execute(
                select(func.count(ProductMedia.id)).select_from(
                    base_query.where(ProductMedia.media_type == MediaType.IMAGE).subquery()
                )
            )
            total_images = images_result.scalar()
            
            videos_result = await db.execute(
                select(func.count(ProductMedia.id)).select_from(
                    base_query.where(ProductMedia.media_type == MediaType.VIDEO).subquery()
                )
            )
            total_videos = videos_result.scalar()
            
            documents_result = await db.execute(
                select(func.count(ProductMedia.id)).select_from(
                    base_query.where(ProductMedia.media_type == MediaType.DOCUMENT).subquery()
                )
            )
            total_documents = documents_result.scalar()
            
            audio_result = await db.execute(
                select(func.count(ProductMedia.id)).select_from(
                    base_query.where(ProductMedia.media_type == MediaType.AUDIO).subquery()
                )
            )
            total_audio = audio_result.scalar()
            
            # Status counts
            active_result = await db.execute(
                select(func.count(ProductMedia.id)).select_from(
                    base_query.where(ProductMedia.status == MediaStatus.ACTIVE).subquery()
                )
            )
            active_media = active_result.scalar()
            
            processing_result = await db.execute(
                select(func.count(ProductMedia.id)).select_from(
                    base_query.where(ProductMedia.status == MediaStatus.PROCESSING).subquery()
                )
            )
            processing_media = processing_result.scalar()
            
            failed_result = await db.execute(
                select(func.count(ProductMedia.id)).select_from(
                    base_query.where(ProductMedia.status == MediaStatus.FAILED).subquery()
                )
            )
            failed_media = failed_result.scalar()
            
            # Storage statistics
            storage_result = await db.execute(
                select(
                    func.sum(ProductMedia.file_size),
                    func.avg(ProductMedia.file_size)
                ).select_from(base_query.subquery())
            )
            total_storage_size, average_file_size = storage_result.first()
            
            # Format distribution
            format_result = await db.execute(
                select(
                    ProductMedia.image_format,
                    func.count(ProductMedia.id)
                ).where(
                    ProductMedia.media_type == MediaType.IMAGE
                ).group_by(ProductMedia.image_format)
            )
            media_by_format = {str(format): count for format, count in format_result.all()}
            
            # Top viewed media
            top_viewed_result = await db.execute(
                select(ProductMedia).select_from(base_query.subquery()).order_by(
                    desc(ProductMedia.views_count)
                ).limit(10)
            )
            top_viewed_media = [
                {
                    "id": media.id,
                    "filename": media.original_filename,
                    "views": media.views_count,
                    "type": media.media_type.value
                }
                for media in top_viewed_result.scalars().all()
            ]
            
            return MediaAnalytics(
                total_media=total_media or 0,
                total_images=total_images or 0,
                total_videos=total_videos or 0,
                total_documents=total_documents or 0,
                total_audio=total_audio or 0,
                active_media=active_media or 0,
                processing_media=processing_media or 0,
                failed_media=failed_media or 0,
                total_storage_size=total_storage_size or 0,
                average_file_size=float(average_file_size or 0),
                media_by_format=media_by_format,
                top_viewed_media=top_viewed_media
            )
            
        except Exception as e:
            logger.error(f"Error getting media analytics: {e}")
            raise
    
    @staticmethod
    async def create_optimization_profile(
        db: AsyncSession,
        profile_data: MediaOptimizationProfileCreate
    ) -> MediaOptimizationProfile:
        """Create a new media optimization profile"""
        try:
            profile = MediaOptimizationProfile(**profile_data.dict())
            db.add(profile)
            await db.commit()
            await db.refresh(profile)
            
            logger.info(f"Created optimization profile '{profile.name}'")
            return profile
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error creating optimization profile: {e}")
            raise
    
    @staticmethod
    async def get_optimization_profiles(
        db: AsyncSession,
        include_inactive: bool = False
    ) -> List[MediaOptimizationProfile]:
        """Get all optimization profiles"""
        query = select(MediaOptimizationProfile)
        
        if not include_inactive:
            query = query.where(MediaOptimizationProfile.is_active == True)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def track_media_usage(
        db: AsyncSession,
        media_id: int,
        usage_type: str,
        user_id: Optional[int] = None,
        session_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        referrer: Optional[str] = None,
        page_url: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> MediaUsage:
        """Track media usage for analytics"""
        try:
            usage = MediaUsage(
                media_id=media_id,
                usage_type=usage_type,
                user_id=user_id,
                session_id=session_id,
                ip_address=ip_address,
                user_agent=user_agent,
                referrer=referrer,
                page_url=page_url,
                context=context
            )
            
            db.add(usage)
            
            # Update media views count
            media = await ProductMediaService.get_media_by_id(db, media_id)
            if media and usage_type == "view":
                media.views_count += 1
            
            await db.commit()
            await db.refresh(usage)
            
            logger.info(f"Tracked {usage_type} for media {media_id}")
            return usage
            
        except Exception as e:
            await db.rollback()
            logger.error(f"Error tracking media usage: {e}")
            raise
    
    @staticmethod
    def generate_upload_path(product_id: int, filename: str) -> str:
        """Generate an object key directory (virtual path)."""
        now = datetime.now()
        year_month = now.strftime("%Y/%m")
        return os.path.join(
            ProductMediaService.DEFAULT_OBJECT_PREFIX,
            str(product_id),
            year_month
        )

    @staticmethod
    def generate_object_key(product_id: int, stored_filename: str) -> str:
        now = datetime.now()
        year_month = now.strftime("%Y/%m")
        return "/".join([
            ProductMediaService.DEFAULT_OBJECT_PREFIX,
            str(product_id),
            year_month,
            stored_filename,
        ])

    @staticmethod
    async def upload_stream_to_storage(
        fileobj,
        length: int,
        object_key: str,
        content_type: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        storage = StorageService()
        storage.upload_fileobj(object_key, fileobj, length, content_type, metadata)

    @staticmethod
    async def media_url(object_key: str, expiry_seconds: int = 3600) -> str:
        import os
        # Allow override via env
        try:
            env_exp = int(os.getenv("MEDIA_URL_EXPIRY", "0") or "0")
            if env_exp > 0:
                expiry_seconds = env_exp
        except Exception:
            pass
        storage = StorageService()
        return storage.generate_presigned_url(object_key, expiry_seconds)
    
    @staticmethod
    async def validate_file_upload(
        filename: str,
        file_size: int,
        mime_type: str,
        allowed_types: List[str] = None,
        max_file_size: int = 10 * 1024 * 1024  # 10MB default
    ) -> Tuple[bool, str]:
        """Validate file upload"""
        if allowed_types is None:
            allowed_types = ['image/jpeg', 'image/png', 'image/webp', 'image/gif']
        
        # Check file size
        if file_size > max_file_size:
            return False, f"File size {file_size} exceeds maximum allowed size {max_file_size}"
        
        # Check MIME type
        if mime_type not in allowed_types:
            return False, f"MIME type {mime_type} is not allowed. Allowed types: {allowed_types}"
        
        # Check file extension
        file_ext = ProductMediaService.get_file_extension(filename)
        if not file_ext:
            return False, "File must have a valid extension"
        
        return True, "File validation passed"
