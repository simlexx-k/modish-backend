"""
Notification endpoints for Modish Mix Store Backend
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional
from datetime import datetime

from app.db.database import get_db
from app.models.notification import Notification, NotificationTemplate, NotificationStatus
from app.models.user import User
from app.schemas.notification import (
    NotificationCreate, NotificationResponse, SMSNotificationRequest, 
    WhatsAppNotificationRequest, NotificationHealthCheck
)
from app.services.notification_service import notification_service
from app.api.v1.endpoints.auth import get_current_user
from app.core.logging import get_logger

router = APIRouter()
admin_router = APIRouter()
logger = get_logger(__name__)

# Public endpoints
@router.post("/sms/send", status_code=status.HTTP_200_OK)
async def send_sms(
    sms_request: SMSNotificationRequest,
    db: AsyncSession = Depends(get_db)
):
    """Send SMS notification"""
    try:
        result = await notification_service.send_sms(
            sms_request.phone_number,
            sms_request.message,
            sms_request.user_id,
            db
        )
        
        if result.get("success"):
            logger.info(f"SMS sent successfully to {sms_request.phone_number}")
            return {
                "success": True,
                "message": "SMS sent successfully",
                "provider_message_id": result.get("provider_message_id"),
                "cost": result.get("cost")
            }
        else:
            logger.error(f"SMS sending failed: {result.get('error')}")
            raise HTTPException(
                status_code=400,
                detail=f"Failed to send SMS: {result.get('error')}"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending SMS: {e}")
        raise HTTPException(
            status_code=500,
            detail="An error occurred while sending SMS"
        )

@router.post("/whatsapp/send", status_code=status.HTTP_200_OK)
async def send_whatsapp(
    whatsapp_request: WhatsAppNotificationRequest,
    db: AsyncSession = Depends(get_db)
):
    """Send WhatsApp notification"""
    try:
        result = await notification_service.send_whatsapp(
            whatsapp_request.phone_number,
            whatsapp_request.message,
            whatsapp_request.user_id,
            db
        )
        
        if result.get("success"):
            logger.info(f"WhatsApp message sent successfully to {whatsapp_request.phone_number}")
            return {
                "success": True,
                "message": "WhatsApp message sent successfully",
                "provider_message_id": result.get("provider_message_id")
            }
        else:
            logger.error(f"WhatsApp sending failed: {result.get('error')}")
            raise HTTPException(
                status_code=400,
                detail=f"Failed to send WhatsApp message: {result.get('error')}"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending WhatsApp message: {e}")
        raise HTTPException(
            status_code=500,
            detail="An error occurred while sending WhatsApp message"
        )

@router.get("/health", response_model=NotificationHealthCheck)
async def notification_health_check():
    """Check notification service health"""
    try:
        # Test Africa's Talking connection
        test_sms = await notification_service.send_sms("254700000000", "Test message")
        africas_talking_connected = test_sms.get("success", False)
        
        # Test WhatsApp connection
        test_whatsapp = await notification_service.send_whatsapp("254700000000", "Test message")
        whatsapp_connected = test_whatsapp.get("success", False)
        
        status_msg = "healthy" if (africas_talking_connected or whatsapp_connected) else "unhealthy"
        
        return NotificationHealthCheck(
            status=status_msg,
            africas_talking_connected=africas_talking_connected,
            whatsapp_connected=whatsapp_connected,
            email_service_available=False,
            last_sms_sent=None,
            last_whatsapp_sent=None
        )
        
    except Exception as e:
        logger.error(f"Notification health check error: {e}")
        return NotificationHealthCheck(
            status="error",
            africas_talking_connected=False,
            whatsapp_connected=False,
            email_service_available=False,
            last_sms_sent=None,
            last_whatsapp_sent=None
        )

# Admin endpoints
@admin_router.post("/notifications/send", response_model=NotificationResponse)
async def send_notification(
    notification_data: NotificationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Send notification to user (admin only)"""
    if current_user.role not in ["admin", "manager"]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    try:
        # Create notification record
        notification = Notification(
            user_id=notification_data.user_id,
            type=notification_data.type.value,
            template=notification_data.template.value,
            priority=notification_data.priority.value,
            status=NotificationStatus.PENDING.value,
            message="Notification message",  # Placeholder
            language=notification_data.language,
            template_data=notification_data.metadata
        )
        
        db.add(notification)
        await db.commit()
        await db.refresh(notification)
        
        logger.info(f"Notification created by admin {current_user.id} for user {notification_data.user_id}")
        
        return notification
        
    except Exception as e:
        logger.error(f"Error creating notification: {e}")
        raise HTTPException(
            status_code=500,
            detail="An error occurred while creating notification"
        )
