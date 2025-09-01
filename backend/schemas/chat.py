from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class ChatMessage(BaseModel):
    """Schema for chat message"""
    id: int
    content: str
    sender: str  # "patient", "agent", "ai"
    message_type: str = "text"
    timestamp: datetime


class MediaFile(BaseModel):
    """Schema for media file in unified send message"""
    file_path: str
    caption: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "file_path": "/uploads/document.pdf",
                "caption": "Chapter 1 Notes"
            }
        }


class SendTextMessageRequest(BaseModel):
    """Schema for sending a text message via WhatsApp"""
    tenant_id: int
    department_id: int
    conversation_id: int
    text: str
    sender_user_id: Optional[int] = None  # ID of the agent/admin sending the message
    sender_type: Optional[str] = "agent"  # "agent", "admin", or "system"
    
    class Config:
        json_schema_extra = {
            "example": {
                "tenant_id": 2,
                "department_id": 1,
                "conversation_id": 5,
                "text": "Hello! 😊 How can I help you today?",
                "sender_user_id": 5,
                "sender_type": "agent"
            }
        }


class SendAttachmentRequest(BaseModel):
    """Schema for sending an attachment via WhatsApp (FormData)"""
    conversation_id: int = Field(..., description="Conversation ID")
    tenant_id: int = Field(..., description="Tenant ID")
    department_id: int = Field(..., description="Department ID")
    caption: Optional[str] = Field(None, description="Optional caption for the attachment")
    sender_user_id: Optional[int] = Field(None, description="ID of the agent/admin sending the message")
    sender_type: str = Field("agent", description="Sender type: agent, admin, or system")
    
    class Config:
        json_schema_extra = {
            "example": {
                "conversation_id": 5,
                "tenant_id": 2,
                "department_id": 1,
                "caption": "Check this document",
                "sender_user_id": 5,
                "sender_type": "agent"
            }
        }


class UnifiedSendMessageRequest(BaseModel):
    """Unified schema for sending any type of content via WhatsApp (legacy)"""
    tenant_id: int
    department_id: int
    conversation_id: int
    
    # Text content (supports emojis)
    text: Optional[str] = None
    
    # Media files
    media_files: Optional[List[MediaFile]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "tenant_id": 2,
                "department_id": 1,
                "conversation_id": 5,
                "text": "Hello! 😊 Here's your document:",
                "media_files": [
                    {
                        "file_path": "/uploads/document.pdf",
                        "caption": "Chapter 1 Notes"
                    }
                ]
            }
        }


class SendMessageRequest(BaseModel):
    """Schema for sending a message"""
    content: str
    message_type: str = "text"
    attachments: Optional[List[Dict[str, Any]]] = None


class ChatSession(BaseModel):
    """Schema for chat session"""
    conversation_id: int
    patient_whatsapp_number: str
    patient_name: str
    assigned_agent: Optional[Dict[str, Any]] = None
    status: str
    messages: List[ChatMessage]


class AgentInfo(BaseModel):
    """Schema for agent information"""
    id: int
    name: str
    email: str


class ConversationSummary(BaseModel):
    """Schema for conversation summary"""
    conversation_id: int
    patient_whatsapp_number: str
    patient_name: str
    last_message: str
    last_message_time: datetime
    assigned_agent_id: Optional[int] = None
    status: str 