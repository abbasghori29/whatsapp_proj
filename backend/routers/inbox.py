from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional
from datetime import datetime, timedelta

from core.database import get_db
from models.conversation import Conversation, Message
from models.patient import Patient
from models.tenant import Tenant, Department
from models.user import User
from schemas.inbox import InboxMessage, InboxFilter


router = APIRouter()


@router.get("/inbox", response_model=List[InboxMessage])
async def get_inbox(
    tenant_id: int = Query(..., description="Required: Filter by tenant ID"),
    department_id: Optional[int] = Query(None, description="Filter by department ID"),
    search: Optional[str] = Query(None, description="Search in patient name or message content"),
    ai_status: Optional[str] = Query(None, description="Filter by AI status: 'true', 'false', or None for all"),
    limit: Optional[int] = Query(50, description="Number of conversations to return"),
    offset: Optional[int] = Query(0, description="Number of conversations to skip"),
    db: Session = Depends(get_db)
):
    """
    Get conversations for a specific tenant and department with filtering options.
    Returns conversations with their latest messages and AI status.
    """
    try:
        # Base query to get latest message per conversation
        subquery = db.query(
            Message.conversation_id,
            func.max(Message.created_at).label('latest_message_time')
        ).group_by(Message.conversation_id).subquery()
        
        # Main query to get conversations with their latest messages
        query = db.query(
            Conversation,
            Patient,
            Message
        ).join(
            Patient, Conversation.patient_whatsapp_number == Patient.whatsapp_number
        ).join(
            Message, Conversation.id == Message.conversation_id
        ).join(
            subquery, 
            (Message.conversation_id == subquery.c.conversation_id) & 
            (Message.created_at == subquery.c.latest_message_time)
        )
        
        # Apply required tenant filter
        query = query.filter(Conversation.tenant_id == tenant_id)
        
        # Apply optional department filter
        if department_id:
            query = query.filter(Conversation.department_id == department_id)
        
        # Apply AI status filter
        if ai_status:
            # Normalize the input
            normalized_status = ai_status.strip().lower()

            if normalized_status == "true":
                query = query.filter(Conversation.is_ai_enabled.is_(True))
            elif normalized_status == "false":
                query = query.filter(Conversation.is_ai_enabled.is_(False))
            elif normalized_status == "none" or normalized_status == "null":
                query = query.filter(Conversation.is_ai_enabled.is_(None))
            # If ai_status is None or any other value, don't filter by AI status
        
        # Apply search filter
        if search:
            search_filter = (
                Patient.name.ilike(f"%{search}%") |
                Message.content.ilike(f"%{search}%") |
                Patient.whatsapp_number.ilike(f"%{search}%")
            )
            query = query.filter(search_filter)
        
        # Apply pagination
        query = query.order_by(desc(Message.created_at)).offset(offset).limit(limit)
        
        # Get results
        results = query.all()
        
        # Convert to response format
        inbox_messages = []
        for conversation, patient, message in results:
            # Get assigned agent info
            assigned_agent = None
            if conversation.assigned_agent_id:
                agent = db.query(User).filter(User.id == conversation.assigned_agent_id).first()
                if agent:
                    assigned_agent = {
                        "id": agent.id,
                        "name": agent.name,
                        "email": agent.email
                    }
            
            # Get department info
            department = None
            if conversation.department_id:
                dept = db.query(Department).filter(Department.id == conversation.department_id).first()
                if dept:
                    department = {
                        "id": dept.id,
                        "name": dept.name,
                        "department_number": dept.department_number
                    }
            
            # Get unread count from the conversation field
            unread_count = conversation.unread_count or 0
            
            inbox_message = InboxMessage(
                conversation_id=conversation.id,
                patient_whatsapp_number=patient.whatsapp_number,
                user_name=patient.name or "Unknown",
                message=message.content,
                timestamp=message.created_at,
                message_type=message.message_type,
                assigned_agent=assigned_agent,
                department=department,
                tenant_id=conversation.tenant_id,
                department_id=conversation.department_id,
                conversation_status=conversation.status,
                is_ai_enabled=conversation.is_ai_enabled,
                unread_count=unread_count
            )
            inbox_messages.append(inbox_message)
        
        return inbox_messages
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching inbox: {str(e)}")


 