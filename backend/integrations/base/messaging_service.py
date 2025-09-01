from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
from pydantic import BaseModel
from datetime import datetime


class MessageAttachment(BaseModel):
    file_type: str
    file_url: str
    file_name: str
    file_size: Optional[int] = None


class Message(BaseModel):
    platform: str
    sender_id: str
    sender_name: Optional[str] = None
    content: str
    message_type: str = "text"
    attachments: Optional[List[MessageAttachment]] = None
    timestamp: datetime
    tenant_id: int
    department_id: Optional[int] = None
    conversation_id: Optional[str] = None
    whatsapp_message_id: Optional[str] = None  # WhatsApp's unique message ID for duplicate detection


class SendMessageRequest(BaseModel):
    recipient_id: str
    content: str
    message_type: str = "text"
    attachments: Optional[List[MessageAttachment]] = None
    tenant_id: int
    department_id: Optional[int] = None


class MessagingService(ABC):
    """Abstract base class for messaging platform integrations"""
    
    def __init__(self, platform: str):
        self.platform = platform

    @abstractmethod
    async def send_message(self, request: SendMessageRequest) -> Dict[str, Any]:
        """Send a message via the platform"""
        pass

    @abstractmethod
    async def receive_message(self, payload: Dict[str, Any]) -> Message:
        """Process incoming message from platform webhook"""
        pass

    @abstractmethod
    async def verify_webhook(self, request_data: Dict[str, Any]) -> bool:
        """Verify webhook signature/token"""
        pass

    @abstractmethod
    async def get_user_info(self, user_id: str, tenant_id: int) -> Dict[str, Any]:
        """Get user information from the platform"""
        pass

    @abstractmethod
    async def is_valid_phone_number(self, phone_number: str) -> bool:
        """Validate phone number format for the platform"""
        pass 