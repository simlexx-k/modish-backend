"""
Notification models for Modish Mix Store Backend
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, JSON, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.database import Base
import enum

class NotificationType(str, enum.Enum):
    """Notification type enumeration"""
    SMS = "sms"
    WHATSAPP = "whatsapp"
    EMAIL = "email"
    PUSH = "push"
    USSD = "ussd"

class NotificationStatus(str, enum.Enum):
    """Notification status enumeration"""
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    CANCELLED = "cancelled"

class NotificationPriority(str, enum.Enum):
    """Notification priority enumeration"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

class NotificationTemplate(str, enum.Enum):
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

class Notification(Base):
    """Notification model"""
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    type = Column(String(20), nullable=False)
    template = Column(String(50), nullable=False)
    priority = Column(String(20), default=NotificationPriority.NORMAL, nullable=False)
    status = Column(String(20), default=NotificationStatus.PENDING, nullable=False)
    
    # Content
    title = Column(String(255))
    message = Column(Text, nullable=False)
    language = Column(String(2), default="EN")
    
    # Recipient details
    recipient_phone = Column(String(20))
    recipient_email = Column(String(255))
    recipient_name = Column(String(100))
    
    # Delivery tracking
    provider_message_id = Column(String(255))
    delivery_attempts = Column(Integer, default=0)
    last_delivery_attempt = Column(DateTime(timezone=True))
    delivered_at = Column(DateTime(timezone=True))
    
    # Additional data
    template_data = Column(JSON)
    scheduled_for = Column(DateTime(timezone=True))
    expires_at = Column(DateTime(timezone=True))
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    sent_at = Column(DateTime(timezone=True))
    
    # Relationships
    user = relationship("User", back_populates="notifications")

# Create indexes for better performance
Index('idx_notifications_user', Notification.user_id)
Index('idx_notifications_type', Notification.type)
Index('idx_notifications_status', Notification.status)
Index('idx_notifications_template', Notification.template)
Index('idx_notifications_priority', Notification.priority)
Index('idx_notifications_created', Notification.created_at)
Index('idx_notifications_scheduled', Notification.scheduled_for)
Index('idx_notifications_user_status', Notification.user_id, Notification.status)
Index('idx_notifications_type_status', Notification.type, Notification.status)
Index('idx_notifications_phone', Notification.recipient_phone)
Index('idx_notifications_email', Notification.recipient_email)

class NotificationTemplate(Base):
    """Notification template model"""
    __tablename__ = "notification_templates"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False)
    type = Column(String(20), nullable=False)
    language = Column(String(2), nullable=False)
    
    # Template content
    subject = Column(String(255))
    message = Column(Text, nullable=False)
    variables = Column(JSON)
    
    # Settings
    is_active = Column(Boolean, default=True)
    priority = Column(String(20), default=NotificationPriority.NORMAL)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# Create indexes for templates
Index('idx_templates_name', NotificationTemplate.name)
Index('idx_templates_type_lang', NotificationTemplate.type, NotificationTemplate.language)
Index('idx_templates_active', NotificationTemplate.is_active)

class NotificationLog(Base):
    """Notification delivery log for tracking and analytics"""
    __tablename__ = "notification_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    notification_id = Column(Integer, ForeignKey("notifications.id"), nullable=False)
    
    # Delivery attempt details
    attempt_number = Column(Integer, nullable=False)
    provider = Column(String(50))
    provider_message_id = Column(String(255))
    
    # Status and response
    status = Column(String(20), nullable=False)
    response_code = Column(String(10))
    response_message = Column(Text)
    
    # Cost tracking (for SMS/WhatsApp)
    cost = Column(String(20))
    currency = Column(String(3))
    
    # Timestamps
    attempted_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    notification = relationship("Notification")

# Create indexes for logs
Index('idx_logs_notification', NotificationLog.notification_id)
Index('idx_logs_status', NotificationLog.status)
Index('idx_logs_provider', NotificationLog.provider)
Index('idx_logs_attempted', NotificationLog.attempted_at)
