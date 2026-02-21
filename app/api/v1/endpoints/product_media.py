"""
Product Media API endpoints for Modish Mix Store Backend
"""

from typing import List, Optional
import io
from fastapi import APIRouter, Depends, HTTPException, Query, status, UploadFile, File, Form
from fastapi.responses import StreamingResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
import os

from app.db.database import get_db
from app.api.v1.endpoints.auth import get_current_user
from app.models.user import User, UserRole
from app.services.product_media_service import ProductMediaService
from app.services.storage_service import StorageService
from app.schemas.product_media import (
    ProductMediaResponse, MediaOptimizationProfileResponse, MediaAnalytics,
    MediaSearchFilters, ProductMediaUpdate, MediaOptimizationProfileCreate,
    MediaOptimizationProfileUpdate, MediaUploadRequest, BulkMediaUploadRequest,
    ThumbnailGenerationRequest, MediaProcessingRequest, ProductMediaCreate
)
from app.core.logging import get_logger

logger = get_logger(__name__)

# Public router for media browsing
router = APIRouter()

# Admin router for media management
admin_router = APIRouter()

async def get_current_admin_user(user: User = Depends(get_current_user)) -> User:
    if user.role not in [UserRole.ADMIN.value, UserRole.MANAGER.value]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
    return user

# ============================================================================
# PUBLIC ENDPOINTS
# ============================================================================

@router.get("/products/{product_id}/media", response_model=List[ProductMediaResponse])
async def get_product_media(
    product_id: int,
    variant_id: Optional[int] = Query(None, description="Filter by variant ID"),
    include_inactive: bool = Query(False, description="Include inactive media"),
    db: AsyncSession = Depends(get_db)
):
    """Get all media for a specific product"""
    try:
        media = await ProductMediaService.get_product_media(
            db, product_id, variant_id, include_inactive
        )
        return media
    except Exception as e:
        logger.error(f"Error getting product media: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve product media"
        )

@router.get("/media/{media_id}", response_model=ProductMediaResponse)
async def get_media(
    media_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific media by ID"""
    try:
        media = await ProductMediaService.get_media_by_id(db, media_id)
        if not media:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Media not found"
            )
        return media
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting media: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve media"
        )

@router.post("/media/{media_id}/track-usage")
async def track_media_usage(
    media_id: int,
    usage_type: str = Form(..., description="Type of usage (view, download, share)"),
    session_id: Optional[str] = Form(None),
    ip_address: Optional[str] = Form(None),
    user_agent: Optional[str] = Form(None),
    referrer: Optional[str] = Form(None),
    page_url: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    """Track media usage for analytics"""
    try:
        user_id = current_user.id if current_user else None
        
        usage = await ProductMediaService.track_media_usage(
            db, media_id, usage_type, user_id, session_id,
            ip_address, user_agent, referrer, page_url
        )
        
        return {"message": "Usage tracked successfully", "usage_id": usage.id}
        
    except Exception as e:
        logger.error(f"Error tracking media usage: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to track media usage"
        )

@router.get("/media/{media_id}/serve")
async def serve_media_file(
    media_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Stream media bytes through the API, avoiding direct MinIO exposure."""
    media = await ProductMediaService.get_media_by_id(db, media_id)
    if not media or not media.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not found")

    if media.storage_provider == "remote" and media.storage_path and media.storage_path.startswith("http"):
        return RedirectResponse(media.storage_path)

    object_key = ProductMediaService.resolve_object_key(media)
    if not object_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media storage missing")

    storage = StorageService()
    try:
        obj = storage.client.get_object(storage.cfg.bucket, object_key)
    except Exception as exc:  # pragma: no cover - surfaced as 404
        logger.error(f"Unable to fetch media object {media_id}: {exc}")
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not available")

    def iterfile():
        try:
            for chunk in obj.stream(32 * 1024):
                yield chunk
        finally:
            obj.close()
            obj.release_conn()

    headers = {"Cache-Control": "public, max-age=900"}
    if media.file_size:
        headers["Content-Length"] = str(media.file_size)

    return StreamingResponse(iterfile(), media_type=media.mime_type or "application/octet-stream", headers=headers)

# ============================================================================
# ADMIN ENDPOINTS
# ============================================================================
'''

@admin_router.post("/products/{product_id}/media/upload")
async def upload_product_media(
    product_id: int,
    file: UploadFile = File(...),
    variant_id: Optional[int] = Form(None),
    media_type: str = Form("image"),
    alt_text: Optional[str] = Form(None),
    caption: Optional[str] = Form(None),
    is_primary: bool = Form(False),
    tags: Optional[str] = Form(None),  # Comma-separated tags
    optimization_level: str = Form("standard"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Upload media for a product (Admin only)"""
    try:
        # Validate file
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No file provided"
            )
        
        # Read file content first to get size
        content = await file.read()
        file_size = len(content)
        
        # Get mime type from file content type or detect it
        mime_type = file.content_type or "application/octet-stream"
        
        # Parse tags
        tag_list = None
        if tags:
            tag_list = [tag.strip() for tag in tags.split(",") if tag.strip()]
        
        # Generate filenames and paths
        storage_path = ProductMediaService.generate_upload_path(product_id, file.filename)
        stored_filename = ProductMediaService.generate_stored_filename(file.filename, product_id)
        object_key = ProductMediaService.generate_object_key(product_id, stored_filename)
        
        # Create media record with proper file_size and mime_type
        media_data = ProductMediaCreate(
            product_id=product_id,
            variant_id=variant_id,
            media_type=media_type,
            original_filename=file.filename,
            file_size=file_size,  # Now has actual size
            mime_type=mime_type,  # Now has mime type
            alt_text=alt_text,
            caption=caption,
            is_primary=is_primary,
            tags=tag_list,
            optimization_level=optimization_level
        )

        # Create DB record with UPLOADING status
        media = await ProductMediaService.create_media_record(db, media_data, stored_filename, storage_path)

        # Upload to MinIO
        await ProductMediaService.upload_stream_to_storage(
            io.BytesIO(content),
            file_size,
            object_key,
            content_type=mime_type,
            metadata={"product_id": str(product_id)}
        )

        # Finalize media record: set status ACTIVE
        media.status = "active"
        media.storage_path = object_key
        await db.commit()
        await db.refresh(media)

        # Build URL (presigned or public)
        url = await ProductMediaService.media_url(object_key, expiry_seconds=3600)

        return {
            "message": "Media uploaded successfully",
            "media_id": media.id,
            "stored_filename": stored_filename,
            "object_key": object_key,
            "url": url,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error uploading media: {e}")  # Use exception to get full traceback
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload media: {str(e)}" if os.getenv("DEBUG") == "true" else "Failed to upload media"
        )
'''
@admin_router.post("/products/{product_id}/media/upload")
async def upload_product_media(
    product_id: int,
    file: UploadFile = File(...),
    variant_id: Optional[int] = Form(None),
    media_type: str = Form("image"),
    alt_text: Optional[str] = Form(None),
    caption: Optional[str] = Form(None),
    is_primary: bool = Form(False),
    tags: Optional[str] = Form(None),
    optimization_level: str = Form("standard"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
):
    try:
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file provided")

        content = await file.read()
        file_size = len(content)
        mime_type = file.content_type or "application/octet-stream"

        tag_list = [t.strip() for t in tags.split(",")] if tags else None

        storage_path   = ProductMediaService.generate_upload_path(product_id, file.filename)
        stored_filename = ProductMediaService.generate_stored_filename(file.filename, product_id)
        object_key     = ProductMediaService.generate_object_key(product_id, stored_filename)

        media_data = ProductMediaCreate(
            product_id=product_id,
            variant_id=variant_id,
            media_type=media_type,
            original_filename=file.filename,
            file_size=file_size,
            mime_type=mime_type,
            alt_text=alt_text,
            caption=caption,
            is_primary=is_primary,
            tags=tag_list,
            optimization_level=optimization_level,
        )

        media = await ProductMediaService.create_media_record(
            db, media_data, stored_filename, storage_path
        )

        await ProductMediaService.upload_stream_to_storage(
            io.BytesIO(content),
            file_size,
            object_key,
            content_type=mime_type,
            metadata={"product_id": str(product_id)},
        )

        media.status = "active"
        media.storage_path = object_key
        await db.commit()
        await db.refresh(media)

        url = await ProductMediaService.media_url(object_key, expiry_seconds=3600)

        return {
            "message": "Media uploaded successfully",
            "media_id": media.id,
            "stored_filename": stored_filename,
            "object_key": object_key,
            "url": url,
        }

    except HTTPException:
        await db.rollback()
        raise
    except Exception as e:
        logger.exception(f"Error uploading media: {e}")
        await db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to upload media: {str(e)}" if os.getenv("DEBUG") == "true" else "Failed to upload media",
        )

@admin_router.get("/media", response_model=List[ProductMediaResponse])
async def list_media(
    filters: MediaSearchFilters = Depends(),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """List all media with filters (Admin only)"""
    try:
        media, total = await ProductMediaService.search_media(
            db, filters, skip, limit
        )
        return media
    except Exception as e:
        logger.error(f"Error listing media: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list media"
        )

@admin_router.get("/media/{media_id}", response_model=ProductMediaResponse)
async def get_media_admin(
    media_id: int,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Get a specific media by ID (Admin only)"""
    try:
        media = await ProductMediaService.get_media_by_id(db, media_id)
        if not media:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Media not found"
            )
        return media
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting media: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve media"
        )

@admin_router.put("/media/{media_id}", response_model=ProductMediaResponse)
async def update_media(
    media_id: int,
    update_data: ProductMediaUpdate,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Update a media record (Admin only)"""
    try:
        media = await ProductMediaService.update_media(
            db, media_id, update_data
        )
        if not media:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Media not found"
            )
        return media
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating media: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update media"
        )

@admin_router.delete("/media/{media_id}")
async def delete_media(
    media_id: int,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Delete a media record (Admin only)"""
    try:
        # Soft delete in DB; also try to remove from storage if object exists
        media = await ProductMediaService.get_media_by_id(db, media_id)
        if not media:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not found")

        success = await ProductMediaService.delete_media(db, media_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Media not found"
            )
        # Best-effort storage deletion (ignore errors)
        try:
            if media.storage_path:
                from app.services.storage_service import StorageService
                StorageService().delete_object(media.storage_path)
        except Exception:
            pass
        return {"message": "Media deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting media: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete media"
        )

@admin_router.get("/media/analytics", response_model=MediaAnalytics)
async def get_media_analytics(
    product_id: Optional[int] = Query(None, description="Filter by product ID"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Get media analytics (Admin only)"""
    try:
        analytics = await ProductMediaService.get_media_analytics(db, product_id)
        return analytics
    except Exception as e:
        logger.error(f"Error getting media analytics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve media analytics"
        )

@admin_router.post("/media/optimization-profiles", response_model=MediaOptimizationProfileResponse)
async def create_optimization_profile(
    profile_data: MediaOptimizationProfileCreate,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Create a new media optimization profile (Admin only)"""
    try:
        profile = await ProductMediaService.create_optimization_profile(db, profile_data)
        return profile
    except Exception as e:
        logger.error(f"Error creating optimization profile: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create optimization profile"
        )

@admin_router.get("/media/optimization-profiles", response_model=List[MediaOptimizationProfileResponse])
async def list_optimization_profiles(
    include_inactive: bool = Query(False, description="Include inactive profiles"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """List all optimization profiles (Admin only)"""
    try:
        profiles = await ProductMediaService.get_optimization_profiles(db, include_inactive)
        return profiles
    except Exception as e:
        logger.error(f"Error listing optimization profiles: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list optimization profiles"
        )

@admin_router.post("/media/{media_id}/generate-thumbnails")
async def generate_thumbnails(
    media_id: int,
    request: ThumbnailGenerationRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Generate thumbnails for media (Admin only)"""
    try:
        # TODO: Implement thumbnail generation
        # This would involve:
        # 1. Loading the image
        # 2. Resizing to different dimensions
        # 3. Saving thumbnails
        # 4. Updating the media record
        
        return {
            "message": "Thumbnail generation started",
            "media_id": media_id,
            "sizes": request.sizes
        }
        
    except Exception as e:
        logger.error(f"Error generating thumbnails: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate thumbnails"
        )

@admin_router.post("/media/{media_id}/process")
async def process_media(
    media_id: int,
    request: MediaProcessingRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user)
):
    """Process media (resize, optimize, etc.) (Admin only)"""
    try:
        # TODO: Implement media processing
        # This would involve:
        # 1. Creating a processing job
        # 2. Queuing the job for background processing
        # 3. Returning job status
        
        return {
            "message": "Media processing started",
            "media_id": media_id,
            "operations": request.operations,
            "job_id": 123  # Placeholder
        }
        
    except Exception as e:
        logger.error(f"Error processing media: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process media"
        )
