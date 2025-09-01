from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any, Set
from datetime import datetime, timedelta
import json
import os
import shutil
import requests
import tempfile
from pathlib import Path

from core.database import get_db
from models.conversation import Conversation, Message
from models.patient import Patient
from models.user import User
from models.integration import Integration
from models.attachment import Attachment
from integrations.whatsapp.whatsapp_service import WhatsAppService
from schemas.chat import ChatMessage, SendMessageRequest, ChatSession, UnifiedSendMessageRequest, SendTextMessageRequest, SendAttachmentRequest, MediaFile
from services.media_upload_service import MediaUploadService

from services.platform_factory import PlatformServiceFactory


router = APIRouter(tags=["WhatsApp Chat"])

# Enhanced WebSocket connection manager for conversation assignment
class ConversationAssignmentManager:
    def __init__(self):
        self.active_connections: Dict[int, List[WebSocket]] = {}  # conversation_id -> [websockets]
        self.user_connections: Dict[int, WebSocket] = {}  # user_id -> websocket
        self.conversation_viewers: Dict[int, Set[int]] = {}  # conversation_id -> {user_ids}
        self.user_conversations: Dict[int, Set[int]] = {}  # user_id -> {conversation_ids}
        # Inbox-level connections keyed by tenant/department for realtime inbox updates
        self.inbox_connections: Dict[str, List[WebSocket]] = {}

    def _inbox_key(self, tenant_id: int, department_id: Optional[int]) -> str:
        return f"{tenant_id}:{department_id if department_id is not None else 'all'}"
    
    async def connect(self, websocket: WebSocket, conversation_id: int, user_id: Optional[int] = None):
        await websocket.accept()
        
        # Add to conversation connections
        if conversation_id not in self.active_connections:
            self.active_connections[conversation_id] = []
        self.active_connections[conversation_id].append(websocket)
        
        # Track user connection if provided
        if user_id:
            self.user_connections[user_id] = websocket
            
            # Track conversation viewers
            if conversation_id not in self.conversation_viewers:
                self.conversation_viewers[conversation_id] = set()
            self.conversation_viewers[conversation_id].add(user_id)
            
            # Track user conversations
            if user_id not in self.user_conversations:
                self.user_conversations[user_id] = set()
            self.user_conversations[user_id].add(conversation_id)
    
    def disconnect(self, conversation_id: int, user_id: Optional[int] = None, websocket: Optional[WebSocket] = None):
        # Remove from conversation connections
        if conversation_id in self.active_connections and websocket:
            try:
                self.active_connections[conversation_id].remove(websocket)
                if not self.active_connections[conversation_id]:
                    del self.active_connections[conversation_id]
            except ValueError:
                pass
        
        # Clean up user tracking
        if user_id:
            if user_id in self.user_connections:
                del self.user_connections[user_id]
            
            if conversation_id in self.conversation_viewers:
                self.conversation_viewers[conversation_id].discard(user_id)
                if not self.conversation_viewers[conversation_id]:
                    del self.conversation_viewers[conversation_id]
            
            if user_id in self.user_conversations:
                self.user_conversations[user_id].discard(conversation_id)
                if not self.user_conversations[user_id]:
                    del self.user_conversations[user_id]
    
    async def connect_inbox(self, websocket: WebSocket, tenant_id: int, department_id: Optional[int] = None):
        """Register a websocket to receive inbox-level updates for a tenant/department."""
        await websocket.accept()
        key = self._inbox_key(tenant_id, department_id)
        if key not in self.inbox_connections:
            self.inbox_connections[key] = []
        self.inbox_connections[key].append(websocket)

    def disconnect_inbox(self, tenant_id: int, department_id: Optional[int] = None, websocket: Optional[WebSocket] = None):
        key = self._inbox_key(tenant_id, department_id)
        if key in self.inbox_connections and websocket:
            try:
                self.inbox_connections[key].remove(websocket)
                if not self.inbox_connections[key]:
                    del self.inbox_connections[key]
            except ValueError:
                pass

    async def broadcast_to_inbox(self, tenant_id: int, department_id: Optional[int], message: Dict[str, Any]):
        """Broadcast an inbox update to all listeners for the tenant/department.

        Also sends to tenant-wide listeners (department_id=None) if any.
        """
        payload = json.dumps(message)
        exact_key = self._inbox_key(tenant_id, department_id)
        tenant_key = self._inbox_key(tenant_id, None)

        sent_to: Set[str] = set()

        # Send to exact department channel (if provided)
        for key in [exact_key]:
            if key in self.inbox_connections:
                for websocket in list(self.inbox_connections[key]):
                    try:
                        await websocket.send_text(payload)
                    except:
                        try:
                            self.inbox_connections[key].remove(websocket)
                        except ValueError:
                            pass
                sent_to.add(key)

        # Always send to tenant-wide channel
        if tenant_key in self.inbox_connections and tenant_key not in sent_to:
            for websocket in list(self.inbox_connections[tenant_key]):
                try:
                    await websocket.send_text(payload)
                except:
                    try:
                        self.inbox_connections[tenant_key].remove(websocket)
                    except ValueError:
                        pass
            sent_to.add(tenant_key)

        # If department_id is None, also fan out to ALL department channels for this tenant
        if department_id is None:
            prefix = f"{tenant_id}:"
            for key in list(self.inbox_connections.keys()):
                if key.startswith(prefix) and key not in sent_to:
                    for websocket in list(self.inbox_connections[key]):
                        try:
                            await websocket.send_text(payload)
                        except:
                            try:
                                self.inbox_connections[key].remove(websocket)
                            except ValueError:
                                pass

    async def send_message(self, conversation_id: int, message: str):
        if conversation_id in self.active_connections:
            for websocket in self.active_connections[conversation_id]:
                try:
                    await websocket.send_text(message)
                except:
                    pass  # Connection might be closed
    
    async def broadcast_to_conversation(self, conversation_id: int, message: Dict[str, Any]):
        if conversation_id in self.active_connections:
            message_str = json.dumps(message)
            for websocket in self.active_connections[conversation_id]:
                try:
                    await websocket.send_text(message_str)
                except:
                    pass  # Connection might be closed
    
    async def broadcast_assignment_change(self, conversation_id: int, event_type: str, agent_id: Optional[int] = None, agent_name: Optional[str] = None):
        """Broadcast assignment changes to all viewers of the conversation"""
        event_data = {
            "type": event_type,
            "conversation_id": conversation_id,
            "agent_id": agent_id,
            "agent_name": agent_name,
            "timestamp": datetime.utcnow().isoformat()
        }
        await self.broadcast_to_conversation(conversation_id, event_data)
    
    async def notify_agent_activity(self, conversation_id: int, user_id: int, activity: str):
        """Notify about agent joining/leaving conversation"""
        event_data = {
            "type": f"agent_{activity}",
            "conversation_id": conversation_id,
            "user_id": user_id,
            "timestamp": datetime.utcnow().isoformat()
        }
        await self.broadcast_to_conversation(conversation_id, event_data)
    
    async def broadcast_unread_count_update(self, conversation_id: int, tenant_id: int, department_id: int, unread_count: int):
        """Broadcast unread count update to inbox listeners"""
        message = {
            "type": "unread_count_updated",
            "conversation_id": conversation_id,
            "unread_count": unread_count,
            "tenant_id": tenant_id,
            "department_id": department_id,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        await self.broadcast_to_inbox(tenant_id, department_id, message)
    
    def get_conversation_viewers(self, conversation_id: int) -> Set[int]:
        """Get list of users currently viewing a conversation"""
        return self.conversation_viewers.get(conversation_id, set())
    
    def is_user_viewing_conversation(self, user_id: int, conversation_id: int) -> bool:
        """Check if a user is currently viewing a conversation"""
        return conversation_id in self.conversation_viewers and user_id in self.conversation_viewers[conversation_id]

manager = ConversationAssignmentManager()


@router.post("/chat/send-message")
async def send_message(
    request: SendTextMessageRequest,
    db: Session = Depends(get_db)
):
    """
    Send a text message via WhatsApp
    
    Send a simple text message to a WhatsApp conversation.
    Supports emojis and Unicode characters.
    """
    try:
        # Validate conversation exists and belongs to tenant/department
        conversation = db.query(Conversation).filter(
            Conversation.id == request.conversation_id,
            Conversation.tenant_id == request.tenant_id,
            Conversation.department_id == request.department_id
        ).first()
        
        if not conversation:
            raise HTTPException(
                status_code=404, 
                detail="Conversation not found or not authorized for this tenant/department"
            )
        
        # Get platform integration for this tenant/department
        integration = db.query(Integration).filter(
            Integration.tenant_id == request.tenant_id,
            Integration.department_id == request.department_id,
            Integration.platform == "whatsapp",  # For now, hardcoded to WhatsApp
            Integration.is_active == True
        ).first()
        
        if not integration:
            raise HTTPException(
                status_code=404, 
                detail="No active WhatsApp integration found for this tenant/department"
            )
        
        # Create platform service using factory
        platform_service = PlatformServiceFactory.create_service_from_db(
            db, "whatsapp", request.tenant_id, request.department_id
        )
        
        # Send text message
        if request.text:
            print(f"Sending text message: {request.text}")
            
            # Send via platform
            from integrations.base.messaging_service import SendMessageRequest as PlatformRequest
            platform_request = PlatformRequest(
                recipient_id=conversation.patient_whatsapp_number,
                content=request.text,
                message_type="text",
                tenant_id=request.tenant_id,
                department_id=request.department_id
            )
            
            platform_result = await platform_service.send_message(platform_request)
            
            # Save to database
            db_message = Message(
                conversation_id=request.conversation_id,
                sender_user_id=request.sender_user_id,
                sender_type=request.sender_type or "agent",
                content=request.text,
                message_type="text"
            )
            db.add(db_message)
            db.commit()
            db.refresh(db_message)
            
            # Update conversation timestamp and mark agent action
            conversation.updated_at = datetime.utcnow()
            
            # Reset unread count when agent sends message
            conversation.unread_count = 0
            # No need to commit here since we're already committing db_message above
            new_unread_count = 0
            
            # Broadcast unread count update
            await manager.broadcast_unread_count_update(
                conversation_id=conversation.id,
                tenant_id=request.tenant_id,
                department_id=request.department_id,
                unread_count=new_unread_count
            )
            
            # Broadcast inbox update (agent message) with updated unread count
            try:

                await manager.broadcast_to_inbox(
                    tenant_id=request.tenant_id,
                    department_id=request.department_id,
                    message={
                        "type": "inbox_updated",
                        "conversation_id": request.conversation_id,
                        "tenant_id": request.tenant_id,
                        "department_id": request.department_id,
                        "last_message": request.text,
                        "message_type": "text",
                        "timestamp": db_message.created_at.isoformat(),
                        "unread_count": new_unread_count
                    }
                )
            except Exception:
                pass

            # Notify WebSocket clients
            await manager.broadcast_to_conversation(request.conversation_id, {
                "type": "message",
                "message_id": db_message.id,
                "content": request.text,
                "sender_type": request.sender_type or "agent",
                "sender_user_id": request.sender_user_id,
                "timestamp": db_message.created_at.isoformat()
            })
            
            return {
                "status": "success",
                "conversation_id": request.conversation_id,
                "tenant_id": request.tenant_id,
                "department_id": request.department_id,
                "message_id": db_message.id,
                "platform_result": platform_result
            }
        else:
            raise HTTPException(status_code=400, detail="Text message is required")
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error sending message: {str(e)}")


@router.post("/chat/send-attachment")
async def send_attachment(
    file: UploadFile = File(...),
    conversation_id: int = Form(...),
    tenant_id: int = Form(...),
    department_id: int = Form(...),
    caption: str = Form(None),
    sender_user_id: int = Form(None),
    sender_type: str = Form("agent"),
    db: Session = Depends(get_db)
):
    """
    Send an attachment via WhatsApp using FormData
    
    Upload and send media files (images, documents, videos, audio) to a WhatsApp conversation.
    The system automatically detects file type from the uploaded file.
    
    Example FormData:
    - file: [binary file data]
    - conversation_id: 123
    - tenant_id: 2
    - department_id: 1
    - caption: "Check this out!"
    - sender_user_id: 5
    - sender_type: "agent"
    
    Supported file types: images (jpg, png, gif), documents (pdf, doc), videos (mp4), audio (mp3, wav)
    Maximum file size: 16MB (WhatsApp limit)
    """
    try:
        # Validate conversation exists and belongs to tenant/department
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id,
            Conversation.tenant_id == tenant_id,
            Conversation.department_id == department_id
        ).first()
        
        if not conversation:
            raise HTTPException(
                status_code=404, 
                detail="Conversation not found or not authorized for this tenant/department"
            )
        
        # Get platform integration for this tenant/department
        integration = db.query(Integration).filter(
            Integration.tenant_id == tenant_id,
            Integration.department_id == department_id,
            Integration.platform == "whatsapp",  # For now, hardcoded to WhatsApp
            Integration.is_active == True
        ).first()
        
        if not integration:
            raise HTTPException(
                status_code=404, 
                detail="No active WhatsApp integration found for this tenant/department"
            )
        
        # Create media upload service
        phone_number_id = integration.config.get("phone_number_id") if integration.config else None
        access_token = integration.config.get("access_token") if integration.config else None
        media_upload_service = MediaUploadService(
            access_token=access_token,
            phone_number_id=phone_number_id
        )
        
        # Validate file
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file provided")
        
        # Sanitize filename (remove any path components)
        original_filename = file.filename
        safe_filename = os.path.basename(original_filename)
        
        print(f"📁 Received file: {original_filename}")
        print(f"📁 Safe filename: {safe_filename}")
        print(f"📁 File content type: {file.content_type}")
        print(f"📁 File size: {file.size if hasattr(file, 'size') else 'Unknown'}")
        
        # Check file size (WhatsApp limit is 16MB)
        file_size = 0
        file_content = b""
        while chunk := await file.read(8192):
            file_size += len(chunk)
            file_content += chunk
            if file_size > 16 * 1024 * 1024:  # 16MB
                raise HTTPException(status_code=400, detail="File too large. Maximum size is 16MB")
        
        # Reset file pointer for processing
        await file.seek(0)
        
        # Save file temporarily
        file_extension = os.path.splitext(safe_filename)[1] if safe_filename else ''
        print(f"📁 File extension: {file_extension}")
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as temp_file:
            shutil.copyfileobj(file.file, temp_file)
            temp_file_path = temp_file.name
            print(f"📁 Temporary file path: {temp_file_path}")
        
        try:
            # Auto-detect file type from file content
            print(f"🔍 Auto-detecting file type for: {safe_filename}")
            detected_type = media_upload_service.detect_file_type(temp_file_path, safe_filename)
            if not detected_type:
                raise HTTPException(status_code=400, detail=f"Could not detect file type for: {safe_filename}")
            
            file_type = detected_type
            print(f"✅ Auto-detected file type: {file_type}")
            
            # Final validation
            if not media_upload_service.validate_file_type(file_type):
                raise HTTPException(status_code=400, detail=f"Unsupported file type: {file_type}")
            
            # Upload media to WhatsApp
            print(f"Uploading {safe_filename} to WhatsApp...")
            print(f"📁 Using filename: {safe_filename}")
            print(f"📁 File type: {file_type}")
            upload_result = await media_upload_service.upload_media_file(
                temp_file_path, safe_filename, file_type
            )
            
            print(f"Upload result: {upload_result}")
            
            if upload_result["success"]:
                # Send media message via WhatsApp
                media_id = upload_result["media_id"]
                
                # Prepare media message data
                media_type = media_upload_service._get_whatsapp_media_type(file_type)
                
                # Send via WhatsApp API
                phone_number_id = integration.config.get("phone_number_id") if integration.config else None
                media_url = f"https://graph.facebook.com/v20.0/{phone_number_id}/messages"
                access_token = integration.config.get("access_token") if integration.config else None
                headers = {
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json"
                }
                
                data = {
                    "messaging_product": "whatsapp",
                    "to": conversation.patient_whatsapp_number,
                    "type": media_type
                }
                
                # Add media-specific data
                if media_type == "image":
                    data["image"] = {"id": media_id}
                    if caption:
                        data["image"]["caption"] = caption
                elif media_type == "document":
                    data["document"] = {
                        "id": media_id,
                        "filename": safe_filename  # Add filename for documents
                    }
                    if caption:
                        data["document"]["caption"] = caption
                elif media_type == "video":
                    data["video"] = {"id": media_id}
                    if caption:
                        data["video"]["caption"] = caption
                elif media_type == "audio":
                    data["audio"] = {"id": media_id}
                
                # Send the message
                print(f"📤 Sending message with data: {json.dumps(data, indent=2)}")
                response = requests.post(media_url, headers=headers, json=data)
                response_data = response.json()
                
                print(f"📤 WhatsApp response: {json.dumps(response_data, indent=2)}")
                
                if response.status_code == 200:
                    # Save message to database
                    db_message = Message(
                        conversation_id=conversation.id,
                        sender_type=sender_type,
                        content=caption or f"Sent {safe_filename}",
                        message_type="attachment"
                    )
                    db.add(db_message)
                    db.commit()
                    db.refresh(db_message)

                    # Update conversation timestamp and mark agent action
                    conversation.updated_at = datetime.utcnow()
                    
                    # Reset unread count when agent sends attachment
                    conversation.unread_count = 0
                    conversation.updated_at = datetime.utcnow()
                    db.commit()
                    new_unread_count = 0

                    # Broadcast unread count update
                    await manager.broadcast_unread_count_update(
                        conversation_id=conversation.id,
                        tenant_id=tenant_id,
                        department_id=department_id,
                        unread_count=new_unread_count
                    )

                    # Broadcast inbox update (agent attachment)
                    try:

                        await manager.broadcast_to_inbox(
                            tenant_id=tenant_id,
                            department_id=department_id,
                            message={
                                "type": "inbox_updated",
                                "conversation_id": conversation.id,
                                "tenant_id": tenant_id,
                                "department_id": department_id,
                                "last_message": caption if caption else f"Sent {safe_filename}",
                                "message_type": "attachment",
                                "timestamp": db_message.created_at.isoformat(),
                                "unread_count": new_unread_count
                            }
                        )
                    except Exception:
                        pass

                    # Broadcast to WebSocket connections
                    await manager.broadcast_to_conversation(
                        conversation_id,
                        {
                            "type": "attachment_sent",
                            "message_id": db_message.id,
                            "file_name": safe_filename,
                            "caption": caption,
                            "sender_type": sender_type,
                            "timestamp": db_message.created_at.isoformat()
                        }
                    )

                    return {
                        "success": True,
                        "message": "Attachment sent successfully",
                        "message_id": db_message.id,
                        "file_name": safe_filename,
                        "whatsapp_message_id": response_data.get("messages", [{}])[0].get("id")
                    }
                else:
                    raise HTTPException(
                        status_code=500,
                        detail=f"Failed to send attachment via WhatsApp: {response_data}"
                    )
            else:
                raise HTTPException(
                    status_code=500,
                    detail=f"Failed to upload media: {upload_result.get('error', 'Unknown error')}"
                )
                
        finally:
            # Clean up temporary file
            try:
                os.unlink(temp_file_path)
            except:
                pass
                
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error sending attachment: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to send attachment: {str(e)}")


@router.websocket("/chat/{conversation_id}/ws")
async def websocket_endpoint(websocket: WebSocket, conversation_id: int, user_id: Optional[int] = None):
    """WebSocket endpoint for real-time chat with assignment tracking"""
    await manager.connect(websocket, conversation_id, user_id)
    try:
        # Notify that user joined if user_id provided
        if user_id:
            await manager.notify_agent_activity(conversation_id, user_id, "joined")
        
        while True:
            data = await websocket.receive_text()
            
            # Handle incoming WebSocket messages
            try:
                message_data = json.loads(data)
                message_type = message_data.get("type", "")
                
                if message_type == "ping":
                    # Heartbeat to keep connection alive
                    await websocket.send_text(json.dumps({"type": "pong"}))
                elif message_type == "typing":
                    # Broadcast typing indicator
                    await manager.broadcast_to_conversation(conversation_id, {
                        "type": "typing",
                        "user_id": user_id,
                        "conversation_id": conversation_id
                    })
                # Add more message types as needed
                
            except json.JSONDecodeError:
                # Handle non-JSON messages
                await manager.send_message(conversation_id, f"Echo: {data}")
                
    except WebSocketDisconnect:
        # Notify that user left if user_id provided
        if user_id:
            await manager.notify_agent_activity(conversation_id, user_id, "left")
        
        manager.disconnect(conversation_id, user_id, websocket) 


@router.websocket("/inbox/ws")
async def inbox_ws(websocket: WebSocket):
    """WebSocket endpoint for real-time inbox updates per tenant/department.

    Connect with ws://.../api/inbox/ws?tenant_id=27&department_id=3.
    """
    # Extract query params from the websocket request
    try:
        params = websocket.query_params
        tenant_id_param = params.get("tenant_id")
        if tenant_id_param is None:
            # Policy Violation / missing required param
            await websocket.close(code=1008)
            return
        tenant_id = int(tenant_id_param)
        department_id_param = params.get("department_id")
        department_id = int(department_id_param) if department_id_param is not None else None
    except Exception:
        await websocket.close(code=1008)
        return

    await manager.connect_inbox(websocket, tenant_id, department_id)
    try:
        while True:
            # Keep the connection alive and optionally handle simple heartbeats
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except json.JSONDecodeError:
                # Ignore non-JSON pings
                await websocket.send_text(json.dumps({"type": "ack"}))
    except WebSocketDisconnect:
        manager.disconnect_inbox(tenant_id, department_id, websocket)