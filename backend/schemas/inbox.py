from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime


class InboxMessage(BaseModel):
    """Schema for inbox message display"""
    conversation_id: int
    patient_whatsapp_number: str
    user_name: str
    message: str
    timestamp: datetime
    message_type: str = "text"
    assigned_agent: Optional[Dict[str, Any]] = None
    department: Optional[Dict[str, Any]] = None
    tenant_id: int
    department_id: Optional[int] = None
    conversation_status: str
    is_ai_enabled: bool = True
    unread_count: Optional[int] = 0


class InboxFilter(BaseModel):
    """Schema for inbox filters"""
    tenant_id: Optional[int] = None
    department_id: Optional[int] = None
    search: Optional[str] = None
    ai_status: Optional[str] = None  # "enabled", "disabled", or None for all


class InboxStats(BaseModel):
    """Schema for inbox statistics"""
    total_conversations: int
    unassigned_conversations: int
    recent_conversations: int


class ConversationDetail(BaseModel):
    """Schema for detailed conversation information"""
    id: int
    patient_whatsapp_number: str
    tenant_id: int
    department_id: Optional[int] = None
    status: str
    assigned_agent_id: Optional[int] = None
    is_ai_enabled: bool
    created_at: datetime
    updated_at: datetime
    patient: Optional[Dict[str, Any]] = None
    assigned_agent: Optional[Dict[str, Any]] = None
    department: Optional[Dict[str, Any]] = None


class AIToggleRequest(BaseModel):
    """Schema for AI toggle request"""
    is_ai_enabled: bool


class AIToggleResponse(BaseModel):
    """Schema for AI toggle response"""
    conversation_id: int
    is_ai_enabled: bool
    message: str



class JoinLeaveRequest(BaseModel):
    """Schema for join/leave conversation request"""
    agent_id: int


class JoinLeaveResponse(BaseModel):
    """Schema for join/leave conversation response"""
    conversation_id: int
    agent_id: int
    agent_name: str
    action: str  # "joined" or "left"
    message: str 