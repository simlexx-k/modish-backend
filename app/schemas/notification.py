"""
Notification-related Pydantic schemas for Modish Mix Store Backend
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

class NotificationType(str, Enum):
    """Notification type enumeration"""
    SMS = "sms"
    WHATSAPP = "whatsapp"
    EMAIL = "email"
    PUSH = "push"
    USSD = "ussd"

class NotificationStatus(str, Enum):
    """Notification status enumeration"""
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    CANCELLED = "cancelled"

class NotificationPriority(str, Enum):
    """Notification priority enumeration"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

class NotificationTemplate(str, Enum):
    """Notification template types"""
    ORDER_CONFIRMATION = "order_confirmation"
    PAYMENT_SUCCESS = "payment_success"
    PAYMENT_FAILED = "payment_failed"
    ORDER_SHIPPED = "order_shipped"
    ORDER_DELIVERED = "order_delivered"
    ACCOUNT_VERIFICATION = "account_verification"
    PASSWORD_RESET = "password_reset"
    PROMOTIONAL = "promotional"
    STOCK_ALERT = "stock_alert"
    REVIEW_REMINDER = "review_reminder"

# Base schemas
class NotificationBase(BaseModel):
    """Base notification schema"""
    type: NotificationType
    template: NotificationTemplate
    priority: NotificationPriority = NotificationPriority.NORMAL
    language: str = Field("EN", description="Language code (EN/SW)")

# Create schemas
class NotificationCreate(NotificationBase):
    """Notification creation schema"""
    user_id: int = Field(..., description="User ID to send notification to")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Template variables")
    scheduled_for: Optional[datetime] = Field(None, description="Schedule for future delivery")
    expires_at: Optional[datetime] = Field(None, description="Expiration time")

class NotificationSendRequest(BaseModel):
    """Direct notification send request"""
    phone_number: Optional[str] = Field(None, description="Phone number for SMS/WhatsApp")
    email: Optional[str] = Field(None, description="Email address for email notifications")
    message: str = Field(..., description="Message content")
    type: NotificationType = Field(..., description="Notification type")

class BulkNotificationRequest(BaseModel):
    """Bulk notification request"""
    user_ids: List[int] = Field(..., description="List of user IDs")
    type: NotificationType
    template: NotificationTemplate
    metadata: Optional[Dict[str, Any]] = None
    priority: NotificationPriority = NotificationPriority.NORMAL
    language: str = "EN"

# Response schemas
class NotificationResponse(NotificationBase):
    """Notification response schema"""
    id: int
    user_id: int
    status: NotificationStatus
    title: Optional[str] = None
    message: str
    recipient_phone: Optional[str] = None
    recipient_email: Optional[str] = None
    recipient_name: Optional[str] = None
    provider_message_id: Optional[str] = None
    delivery_attempts: int
    last_delivery_attempt: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None
    scheduled_for: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    sent_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class NotificationTemplateResponse(BaseModel):
    """Notification template response schema"""
    id: int
    name: str
    type: str
    language: str
    subject: Optional[str] = None
    message: str
    variables: Optional[Dict[str, Any]] = None
    is_active: bool
    priority: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class NotificationTemplateCreate(BaseModel):
    """Notification template creation schema"""
    name: str = Field(..., description="Template name")
    type: NotificationType = Field(..., description="Template type")
    language: str = Field("EN", description="Language code")
    subject: Optional[str] = Field(None, description="Email subject")
    message: str = Field(..., description="Template message")
    variables: Optional[Dict[str, Any]] = Field(None, description="Template variables")
    is_active: bool = Field(True, description="Template active status")
    priority: NotificationPriority = NotificationPriority.NORMAL

class NotificationTemplateUpdate(BaseModel):
    """Notification template update schema"""
    subject: Optional[str] = None
    message: Optional[str] = None
    variables: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None
    priority: Optional[NotificationPriority] = None

# Notification list response
class NotificationListResponse(BaseModel):
    """Paginated notification list response"""
    notifications: List[NotificationResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

# SMS/WhatsApp specific schemas
class SMSNotificationRequest(BaseModel):
    """SMS notification request"""
    phone_number: str = Field(..., description="Phone number")
    message: str = Field(..., description="SMS message")
    user_id: Optional[int] = Field(None, description="User ID for tracking")

class WhatsAppNotificationRequest(BaseModel):
    """WhatsApp notification request"""
    phone_number: str = Field(..., description="Phone number")
    message: str = Field(..., description="WhatsApp message")
    user_id: Optional[int] = Field(None, description="User ID for tracking")

# Notification analytics
class NotificationAnalytics(BaseModel):
    """Notification analytics for admin dashboard"""
    total_notifications: int
    sent_notifications: int
    delivered_notifications: int
    failed_notifications: int
    pending_notifications: int
    sms_count: int
    whatsapp_count: int
    email_count: int
    success_rate: float
    total_cost: Optional[str] = None
    currency: Optional[str] = None

# Health check
class NotificationHealthCheck(BaseModel):
    """Notification service health check"""
    status: str
    africas_talking_connected: bool
    whatsapp_connected: bool
    email_service_available: bool
    last_sms_sent: Optional[datetime] = None
    last_whatsapp_sent: Optional[datetime] = None
