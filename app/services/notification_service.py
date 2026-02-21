"""
Notification service for Modish Mix Store Backend
"""

import json
import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from decimal import Decimal
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.core.logging import get_logger
from app.models.notification import (
    Notification, NotificationType, NotificationStatus, 
    NotificationPriority, NotificationTemplate
)
from app.models.user import User
from app.db.database import get_db

logger = get_logger(__name__)

class NotificationService:
    """Service for sending notifications via different channels"""
    
    def __init__(self):
        self.africas_talking_api_key = settings.AFRICAS_TALKING_API_KEY
        self.africas_talking_username = settings.AFRICAS_TALKING_USERNAME
        self.whatsapp_business_token = settings.WHATSAPP_BUSINESS_TOKEN
        self.whatsapp_phone_number_id = settings.WHATSAPP_PHONE_NUMBER_ID
        
    async def send_sms(self, phone_number: str, message: str, user_id: Optional[int] = None, db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Send SMS via Africa's Talking"""
        try:
            formatted_phone = self._format_phone_number(phone_number)
            
            data = {
                "username": self.africas_talking_username,
                "to": formatted_phone,
                "message": message,
                "from": "ModishMix"
            }
            
            headers = {
                "apiKey": self.africas_talking_api_key,
                "Content-Type": "application/x-www-form-urlencoded"
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.africastalking.com/version1/messaging",
                    data=data,
                    headers=headers,
                    timeout=30.0
                )
                
                response_data = response.json()
                
                if response.status_code == 201 and response_data.get("SMSMessageData"):
                    sms_data = response_data["SMSMessageData"]
                    recipients = sms_data.get("Recipients", [])
                    
                    if recipients:
                        recipient = recipients[0]
                        success = recipient.get("status") == "Success"
                        
                        result = {
                            "success": success,
                            "provider_message_id": recipient.get("messageId"),
                            "cost": recipient.get("cost"),
                            "status": recipient.get("status")
                        }
                        
                        logger.info(f"SMS sent to {formatted_phone}: {success}")
                        return result
                
                error_msg = response_data.get("SMSMessageData", {}).get("Message", "Unknown error")
                logger.error(f"SMS sending failed: {error_msg}")
                
                return {
                    "success": False,
                    "error": error_msg
                }
                
        except Exception as e:
            logger.error(f"Error sending SMS to {phone_number}: {e}")
            return {"success": False, "error": str(e)}
    
    async def send_whatsapp(self, phone_number: str, message: str, user_id: Optional[int] = None, db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """Send WhatsApp message via WhatsApp Business API"""
        try:
            formatted_phone = self._format_whatsapp_phone(phone_number)
            
            data = {
                "messaging_product": "whatsapp",
                "to": formatted_phone,
                "type": "text",
                "text": {"body": message}
            }
            
            headers = {
                "Authorization": f"Bearer {self.whatsapp_business_token}",
                "Content-Type": "application/json"
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"https://graph.facebook.com/v18.0/{self.whatsapp_phone_number_id}/messages",
                    json=data,
                    headers=headers,
                    timeout=30.0
                )
                
                response_data = response.json()
                
                if response.status_code == 200 and response_data.get("messages"):
                    message_data = response_data["messages"][0]
                    
                    result = {
                        "success": True,
                        "provider_message_id": message_data.get("id"),
                        "status": "sent"
                    }
                    
                    logger.info(f"WhatsApp message sent to {formatted_phone}")
                    return result
                
                error_msg = response_data.get("error", {}).get("message", "Unknown error")
                logger.error(f"WhatsApp sending failed: {error_msg}")
                
                return {
                    "success": False,
                    "error": error_msg
                }
                
        except Exception as e:
            logger.error(f"Error sending WhatsApp to {phone_number}: {e}")
            return {"success": False, "error": str(e)}
    
    def _format_phone_number(self, phone: str) -> str:
        """Format phone number for Kenya (+254)"""
        digits = ''.join(filter(str.isdigit, phone))
        
        if digits.startswith('254'):
            return f"+{digits}"
        elif digits.startswith('0'):
            return f"+254{digits[1:]}"
        elif digits.startswith('7'):
            return f"+254{digits}"
        else:
            return f"+254{digits}"
    
    def _format_whatsapp_phone(self, phone: str) -> str:
        """Format phone number for WhatsApp API"""
        formatted = self._format_phone_number(phone)
        return formatted.replace('+', '')

# Global notification service instance
notification_service = NotificationService()
