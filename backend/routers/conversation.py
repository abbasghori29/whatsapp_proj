from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta

from core.database import get_db
from models.conversation import Conversation, Message
from models.patient import Patient
from models.tenant import Department
from models.user import User
from models.attachment import Attachment
from schemas.inbox import ConversationDetail, AIToggleRequest, AIToggleResponse, JoinLeaveRequest, JoinLeaveResponse

# Import the WebSocket manager for broadcasting assignment changes
from routers.chat import manager


router = APIRouter()


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """Get conversation details with all messages for the past 15 days only"""
    try:
        # Calculate date 15 days ago
        fifteen_days_ago = datetime.utcnow() - timedelta(days=15)
        
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id,
            Conversation.created_at >= fifteen_days_ago
        ).first()
        
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found or older than 15 days")
        
        # Get patient information
        patient = db.query(Patient).filter(
            Patient.whatsapp_number == conversation.patient_whatsapp_number
        ).first()
        
        # Get assigned agent information
        assigned_agent = None
        if conversation.assigned_agent_id:
            agent = db.query(User).filter(User.id == conversation.assigned_agent_id).first()
            if agent:
                assigned_agent = {
                    "id": agent.id,
                    "name": agent.name,
                    "email": agent.email
                }
        
        # Get department information
        department = None
        if conversation.department_id:
            dept = db.query(Department).filter(Department.id == conversation.department_id).first()
            if dept:
                department = {
                    "id": dept.id,
                    "name": dept.name,
                    "department_number": dept.department_number
                }
        
        # Get all messages for this conversation with sender information
        messages = db.query(Message).filter(
            Message.conversation_id == conversation_id
        ).order_by(Message.created_at.asc()).all()
        
        # Get all attachments for this conversation (we'll use this for matching)
        all_attachments = db.query(Attachment).filter(
            Attachment.conversation_id == conversation_id
        ).all()
        
        # Get current assigned agent for message attribution
        all_user_ids = set()
        if conversation.assigned_agent_id:
            all_user_ids.add(conversation.assigned_agent_id)
            
        participants_info = {}
        if all_user_ids:
            participant_users = db.query(User).filter(User.id.in_(all_user_ids)).all()
            for user in participant_users:
                participants_info[user.id] = {
                    "id": user.id,
                    "name": user.name,
                    "email": user.email
                }

        # Format messages with sender information and attachments
        formatted_messages = []
        for message in messages:
            sender_info = {
                "id": message.id,
                "content": message.content,
                "message_type": message.message_type,
                "created_at": message.created_at.isoformat() if message.created_at else None,
                "sender_name": None,
                "sender_type": message.sender_type,
                "sender_user_id": message.sender_user_id,
                "attachments": []
            }
            
            # Add sender name based on sender type and user ID
            if message.sender_type == "patient":
                sender_info["sender_name"] = patient.name if patient else "Patient"
            elif message.sender_type in ["agent", "admin"]:
                # Use the specific sender user ID if available
                if message.sender_user_id and message.sender_user_id in participants_info:
                    user_info = participants_info[message.sender_user_id]
                    sender_info["sender_name"] = user_info["name"]
                elif assigned_agent:
                    # Fall back to assigned agent
                    sender_info["sender_name"] = assigned_agent["name"]
                else:
                    sender_info["sender_name"] = "Agent" if message.sender_type == "agent" else "Admin"
            elif message.sender_type == "bot":
                sender_info["sender_name"] = "AI Assistant"
            else:
                sender_info["sender_name"] = "Unknown"
            
            # Get attachments for this message (if any)
            message_attachments = []
            
            if message.sender_type == "agent" and "Sent " in message.content:
                # For agent messages with "Sent", try to match by filename first
                message_content_lower = message.content.lower()
                
                # Try to extract filename from message content
                for attachment in all_attachments:
                    attachment_name_lower = attachment.original_filename.lower()
                    # Check if the filename appears in the message content
                    if attachment_name_lower in message_content_lower:
                        message_attachments.append(attachment)
                        break
                
                # If no filename match, fall back to timestamp matching with a wide range
                if not message_attachments:
                    message_attachments = db.query(Attachment).filter(
                        Attachment.conversation_id == conversation_id,
                        # Use a very wide range to handle timezone issues (30 minutes)
                        Attachment.created_at >= message.created_at - timedelta(minutes=30),
                        Attachment.created_at <= message.created_at + timedelta(minutes=30)
                    ).all()
            else:
                # For other messages, try timestamp matching with a smaller window
                message_attachments = db.query(Attachment).filter(
                    Attachment.conversation_id == conversation_id,
                    # Get attachments created within 5 minutes of the message
                    Attachment.created_at >= message.created_at - timedelta(minutes=5),
                    Attachment.created_at <= message.created_at + timedelta(minutes=5)
                ).all()
            
            for attachment in message_attachments:
                # Convert file path to use forward slashes for easy preview/download
                file_path = attachment.file_path.replace('\\', '/') if attachment.file_path else ""
                
                attachment_info = {
                    "id": attachment.id,
                    "original_filename": attachment.original_filename,
                    "file_type": attachment.file_type,
                    "file_size": attachment.file_size,
                    "file_path": file_path,
                    "created_at": attachment.created_at.isoformat() if attachment.created_at else None,
                    "is_image": attachment.file_type.startswith('image/') if attachment.file_type else False,
                    "is_document": not attachment.file_type.startswith('image/') if attachment.file_type else True
                }
                sender_info["attachments"].append(attachment_info)
            
            formatted_messages.append(sender_info)
        
        # Prepare patient information
        patient_info = None
        if patient:
            patient_info = {
                "whatsapp_number": patient.whatsapp_number,
                "name": patient.name,
                "email": patient.email
            }
        
        # Assignment history removed - no longer needed

        return {
            "conversation": {
                "id": conversation.id,
                "patient_whatsapp_number": conversation.patient_whatsapp_number,
                "tenant_id": conversation.tenant_id,
                "department_id": conversation.department_id,
                "status": conversation.status,
                "assigned_agent_id": conversation.assigned_agent_id,
                "assignment_status": conversation.assignment_status,
                "assigned_at": conversation.assigned_at.isoformat() if conversation.assigned_at else None,
                "unread_count": conversation.unread_count or 0,
                "is_ai_enabled": conversation.is_ai_enabled,
                "created_at": conversation.created_at.isoformat() if conversation.created_at else None,
                "updated_at": conversation.updated_at.isoformat() if conversation.updated_at else None,
                "patient": patient_info,
                "assigned_agent": assigned_agent,
                "department": department
            },
            "messages": formatted_messages,
            "total_messages": len(formatted_messages)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching conversation: {str(e)}")


@router.put("/conversations/{conversation_id}/ai-toggle", response_model=AIToggleResponse)
async def toggle_ai_status(
    conversation_id: int,
    request: AIToggleRequest,
    db: Session = Depends(get_db)
):
    """Toggle AI status for a conversation"""
    try:
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id
        ).first()
        
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        # Update AI status
        conversation.is_ai_enabled = request.is_ai_enabled
        conversation.updated_at = datetime.utcnow()
        db.commit()
        
        status_text = "enabled" if request.is_ai_enabled else "disabled"
        
        return AIToggleResponse(
            conversation_id=conversation_id,
            is_ai_enabled=request.is_ai_enabled,
            message=f"AI responses {status_text} for conversation {conversation_id}"
        )
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error updating AI status: {str(e)}")



@router.post("/conversations/{conversation_id}/join", response_model=JoinLeaveResponse)
async def join_conversation(
    conversation_id: int,
    request: JoinLeaveRequest,
    db: Session = Depends(get_db)
):
    """Agent joins conversation (for viewing/participating)"""
    print(f"🔴 JOIN CONVERSATION CALLED: conversation_id={conversation_id}, agent_id={request.agent_id}")
    try:
        # Get conversation
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id
        ).first()
        
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        # Get agent
        agent = db.query(User).filter(User.id == request.agent_id).first()
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        # If conversation is unassigned, auto-assign to this agent
        if conversation.assignment_status == "unassigned":
            conversation.assigned_agent_id = request.agent_id
            conversation.assignment_status = "assigned"
            conversation.assigned_at = datetime.utcnow()
        else:
            # If already assigned, update assigned_at to reset unread count reference point
            conversation.assigned_at = datetime.utcnow()
            
        # When agent joins, reset unread count to 0 (they've now "seen" all messages)
        print(f"🔄 AGENT JOIN: Agent {request.agent_id} joining conversation {conversation_id}, resetting unread count to 0")
        conversation.unread_count = 0
        conversation.updated_at = datetime.utcnow()
        new_unread_count = 0
        
        # Commit the database changes FIRST before any risky async operations
        db.commit()
        print(f"✅ DATABASE COMMITTED: Unread count reset to 0")
        
        # Now do the async operations that might fail (but won't rollback our DB changes)
        try:
            from services.logging_service import app_logger
            app_logger.log_info(
                "unread_count_reset_on_join",
                f"Unread count reset to 0 for conversation {conversation_id} due to agent join",
                extra={
                    "conversation_id": conversation_id,
                    "agent_id": request.agent_id,
                    "tenant_id": conversation.tenant_id,
                    "department_id": conversation.department_id
                }
            )
        except Exception as e:
            print(f"❌ Logging error: {e}")
        
        # Broadcast agent join via WebSocket (safe to fail without rollback)
        try:
            await manager.notify_agent_activity(conversation_id, request.agent_id, "joined")
        except Exception as e:
            print(f"❌ Notify activity error: {e}")
        
        # Broadcast unread count update (safe to fail without rollback)
        try:
            await manager.broadcast_unread_count_update(
                conversation_id=conversation_id,
                tenant_id=conversation.tenant_id,
                department_id=conversation.department_id,
                unread_count=new_unread_count
            )
        except Exception as e:
            print(f"❌ Broadcast unread count error: {e}")
        
        # If auto-assigned, also broadcast assignment change (safe to fail)
        if conversation.assignment_status == "assigned" and conversation.assigned_agent_id == request.agent_id:
            try:
                await manager.broadcast_assignment_change(
                    conversation_id, 
                    "conversation_assigned", 
                    request.agent_id, 
                    agent.name
                )
            except Exception as e:
                print(f"❌ Broadcast assignment change error: {e}")

        # Also broadcast to inbox so left list updates in real time
        try:
            await manager.broadcast_to_inbox(
                tenant_id=conversation.tenant_id,
                department_id=conversation.department_id,
                message={
                    "type": "inbox_assignment",
                    "conversation_id": conversation.id,
                    "tenant_id": conversation.tenant_id,
                    "department_id": conversation.department_id,
                    "assignment_status": conversation.assignment_status,
                    "assigned_agent": {"id": agent.id, "name": agent.name, "email": agent.email},
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
        except Exception:
            pass
        
        return JoinLeaveResponse(
            conversation_id=conversation_id,
            agent_id=request.agent_id,
            agent_name=agent.name,
            action="joined",
            message=f"{agent.name} joined the conversation"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error joining conversation: {str(e)}")


@router.post("/conversations/{conversation_id}/leave", response_model=JoinLeaveResponse)
async def leave_conversation(
    conversation_id: int,
    request: JoinLeaveRequest,
    db: Session = Depends(get_db)
):
    """Agent leaves conversation"""
    try:
        # Get conversation
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id
        ).first()
        
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        # Get agent
        agent = db.query(User).filter(User.id == request.agent_id).first()
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        
        # If this agent was assigned, unassign them
        was_assigned = conversation.assigned_agent_id == request.agent_id
        if was_assigned:
            print(f"🔄 Agent {request.agent_id} was assigned to conversation {conversation_id}, unassigning...")
            conversation.assigned_agent_id = None
            conversation.assignment_status = "unassigned"
            conversation.assigned_at = None
        else:
            print(f"ℹ️ Agent {request.agent_id} was not assigned to conversation {conversation_id} (current assignee: {conversation.assigned_agent_id})")
        
        # Reset unread count when agent leaves
        conversation.unread_count = 0
        conversation.updated_at = datetime.utcnow()
        db.commit()
        new_unread_count = 0
        
        # Broadcast agent leave via WebSocket
        await manager.notify_agent_activity(conversation_id, request.agent_id, "left")
        
        # Broadcast unread count update
        await manager.broadcast_unread_count_update(
            conversation_id=conversation_id,
            tenant_id=conversation.tenant_id,
            department_id=conversation.department_id,
            unread_count=new_unread_count
        )
        
        # If this caused unassignment, broadcast that too
        if conversation.assignment_status == "unassigned":
            await manager.broadcast_assignment_change(
                conversation_id, 
                "conversation_unassigned"
            )
        
        # Also broadcast to inbox so left list updates in real time
        try:
            await manager.broadcast_to_inbox(
                tenant_id=conversation.tenant_id,
                department_id=conversation.department_id,
                message={
                    "type": "inbox_assignment",
                    "conversation_id": conversation.id,
                    "tenant_id": conversation.tenant_id,
                    "department_id": conversation.department_id,
                    "assignment_status": conversation.assignment_status,
                    "assigned_agent": None,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
        except Exception:
            pass
        
        return JoinLeaveResponse(
            conversation_id=conversation_id,
            agent_id=request.agent_id,
            agent_name=agent.name,
            action="left",
            message=f"{agent.name} left the conversation"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error leaving conversation: {str(e)}")


 