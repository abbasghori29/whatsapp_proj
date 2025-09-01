import requests
import json
import time
from typing import Dict, List, Optional, Any
from datetime import datetime
import re

from integrations.base.messaging_service import (
    MessagingService, 
    Message, 
    SendMessageRequest, 
    MessageAttachment
)
from models.tenant import Tenant, Department
from models.patient import Patient
from models.conversation import Conversation, Message as DBMessage
from models.integration import Integration
from models.attachment import Attachment
from models.ai_config import TenantPrompt, TenantLLMConfig, TenantEmbeddingConfig, Model
from services.attachment_service import AttachmentService
from services.ai_config_service import AIConfigService
from services.vector_db import VectorDBService
from core.database import get_db
from sqlalchemy.orm import Session



class WhatsAppService(MessagingService):
    """WhatsApp Business API integration service"""
    
    def __init__(self, access_token: str, phone_number_id: str, verify_token: str):
        super().__init__("whatsapp")
        self.access_token = access_token
        self.phone_number_id = phone_number_id
        self.verify_token = verify_token
        self.base_url = "https://graph.facebook.com/v20.0"
        self.attachment_service = AttachmentService()
    
    async def send_message(self, request: SendMessageRequest) -> Dict[str, Any]:
        """Send a WhatsApp message"""
        url = f"{self.base_url}/{self.phone_number_id}/messages"
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }
        
        # Prepare message data
        data = {
            "messaging_product": "whatsapp",
            "to": request.recipient_id,
            "type": request.message_type
        }
        
        if request.message_type == "text":
            data["text"] = {"body": request.content}
        elif request.message_type == "document" and request.attachments:
            # Handle document attachments
            attachment = request.attachments[0]
            data["document"] = {
                "link": attachment.file_url,
                "filename": attachment.file_name
            }
        elif request.message_type == "image" and request.attachments:
            # Handle image attachments
            attachment = request.attachments[0]
            data["image"] = {"link": attachment.file_url}
        
        response = requests.post(url, headers=headers, json=data)
        return response.json()
    
    async def receive_message(self, payload: Dict[str, Any]) -> Message:
        """Process incoming WhatsApp message from webhook"""
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                contacts = value.get("contacts", [])
                messages = value.get("messages", [])
                
                for message in messages:
                    # Extract contact info
                    contact = next((c for c in contacts if c.get("wa_id") == message.get("from")), {})
                    profile = contact.get("profile", {})
                    
                    # Extract message content
                    content = ""
                    message_type = "text"
                    attachments = []
                    
                    if "text" in message:
                        content = message["text"].get("body", "")
                    elif "document" in message:
                        message_type = "document"
                        doc = message["document"]
                        content = doc.get("filename", "Document")
                        # Get media download URL from WhatsApp Media API
                        media_url = await self._get_media_download_url(doc.get("id"))
                        attachments.append(MessageAttachment(
                            file_type=doc.get("mime_type", "application/pdf"),
                            file_url=media_url,
                            file_name=doc.get("filename", "document"),
                            file_size=doc.get("file_size")
                        ))
                    elif "image" in message:
                        message_type = "image"
                        img = message["image"]
                        content = "Image"
                        # Get media download URL from WhatsApp Media API
                        media_url = await self._get_media_download_url(img.get("id"))
                        attachments.append(MessageAttachment(
                            file_type=img.get("mime_type", "image/jpeg"),
                            file_url=media_url,
                            file_name=img.get("filename", "image"),
                            file_size=img.get("file_size")
                        ))
                    
                    return Message(
                        platform="whatsapp",
                        sender_id=message.get("from"),
                        sender_name=profile.get("name", "Unknown"),
                        content=content,
                        message_type=message_type,
                        attachments=attachments if attachments else None,
                        timestamp=datetime.fromtimestamp(int(message.get("timestamp", time.time()))),
                        tenant_id=0,  # Will be determined by routing logic
                        department_id=None,  # Will be determined by routing logic
                        conversation_id=None  # Will be determined by routing logic
                    )
        
        raise ValueError("No valid message found in payload")
    
    async def verify_webhook(self, request_data: Dict[str, Any]) -> bool:
        """Verify WhatsApp webhook"""
        mode = request_data.get("hub.mode")
        token = request_data.get("hub.verify_token")
        challenge = request_data.get("hub.challenge")
        
        if mode == "subscribe" and token == self.verify_token:
            return True
        return False
    
    async def get_user_info(self, user_id: str, tenant_id: int) -> Dict[str, Any]:
        """Get WhatsApp user information"""
        # This would typically call WhatsApp API to get user profile
        # For now, return basic info
        return {
            "user_id": user_id,
            "platform": "whatsapp",
            "phone_number": user_id
        }
    
    async def is_valid_phone_number(self, phone_number: str) -> bool:
        """Validate WhatsApp phone number format"""
        # WhatsApp phone numbers should be in international format without +
        pattern = r'^\d{10,15}$'
        return bool(re.match(pattern, phone_number))
    
    async def _get_media_download_url(self, media_id: str) -> str:
        """Get media download URL from WhatsApp Media API"""
        try:
            print(f"Getting media download URL for media ID: {media_id}")
            
            # First, try to get the media info using the phone_number_id endpoint
            # This is the correct way according to WhatsApp Business API docs
            url = f"https://graph.facebook.com/v20.0/{self.phone_number_id}/media/{media_id}"
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json"
            }
            
            print(f"Making request to: {url}")
            response = requests.get(url, headers=headers)
            print(f"Response status: {response.status_code}")
            
            if response.status_code != 200:
                print(f"Error response: {response.text}")
                # Try alternative method - direct media endpoint
                url = f"https://graph.facebook.com/v20.0/{media_id}"
                print(f"Trying alternative URL: {url}")
                response = requests.get(url, headers=headers)
                print(f"Alternative response status: {response.status_code}")
                
                if response.status_code != 200:
                    print(f"Alternative error response: {response.text}")
                    # Store media metadata without download URL for now
                    print(f"Storing media metadata for {media_id} without download URL")
                    return f"whatsapp://media/{media_id}"  # Placeholder URL
            
            media_data = response.json()
            print(f"Media data: {json.dumps(media_data, indent=2)}")
            
            download_url = media_data.get("url")
            
            if not download_url:
                print(f"No download URL found for media ID: {media_id}")
                return f"whatsapp://media/{media_id}"  # Placeholder URL
            
            print(f"Got media download URL for {media_id}: {download_url}")
            return download_url
            
        except Exception as e:
            print(f"Error getting media download URL for {media_id}: {str(e)}")
            import traceback
            traceback.print_exc()
            return f"whatsapp://media/{media_id}"  # Placeholder URL
    
    async def process_webhook(self, payload: Dict[str, Any], db: Session) -> Dict[str, Any]:
        """Process webhook and handle message routing"""
        try:
            print(f"Processing webhook payload: {json.dumps(payload, indent=2)}")
            
            # Check if this is a status update (not a message)
            for entry in payload.get("entry", []):
                for change in entry.get("changes", []):
                    value = change.get("value", {})
                    if "statuses" in value:
                        print("📊 Received status update - ignoring (this is normal)")
                        return {"status": "success", "message": "Status update received"}
            
            # Extract WhatsApp message ID for duplicate detection
            whatsapp_message_id = None
            for entry in payload.get("entry", []):
                for change in entry.get("changes", []):
                    if change.get("field") == "messages":
                        for msg in change.get("value", {}).get("messages", []):
                            whatsapp_message_id = msg.get("id")
                            break
                        if whatsapp_message_id:
                            break
                if whatsapp_message_id:
                    break
            
            print(f"WhatsApp message ID: {whatsapp_message_id}")
            
            # Check if we already processed this message (duplicate detection)
            if whatsapp_message_id:
                from models.conversation import Message as DBMessage
                existing_message = db.query(DBMessage).filter(
                    DBMessage.whatsapp_message_id == whatsapp_message_id
                ).first()
                
                if existing_message:
                    print(f"Message {whatsapp_message_id} already processed, skipping duplicate")
                    return {"status": "duplicate", "message": "Message already processed"}
            
            message = await self.receive_message(payload)
            print(f"Received message: {message}")
            
            # Set the WhatsApp message ID to prevent future duplicates
            if whatsapp_message_id:
                message.whatsapp_message_id = whatsapp_message_id
            
            # Extract phone_number_id from webhook payload
            webhook_phone_number_id = None
            for entry in payload.get("entry", []):
                for change in entry.get("changes", []):
                    webhook_phone_number_id = change.get("value", {}).get("metadata", {}).get("phone_number_id")
                    break
                if webhook_phone_number_id:
                    break
            
            print(f"Webhook phone_number_id: {webhook_phone_number_id}")
            
            # Find tenant and department based on the phone_number_id that received the message
            tenant, department = await self._find_tenant_and_department_by_phone_number_id(webhook_phone_number_id, db)
            print(f"Found tenant: {tenant}, department: {department}")
            
            if not tenant:
                print("No tenant found for this number")
                return {"status": "error", "message": "No tenant found for this number"}
            
            message.tenant_id = tenant.id
            message.department_id = department.id if department else None
            print(f"Message tenant_id: {message.tenant_id}, department_id: {message.department_id}")
            
            # Find or create patient
            patient = await self._find_or_create_patient(message, db)
            print(f"Patient: {patient.whatsapp_number}")
            
            # Find or create conversation
            conversation = await self._find_or_create_conversation(patient, message, db)
            message.conversation_id = conversation.id
            print(f"Conversation ID: {conversation.id}")
            
            # Determine if this is a brand new conversation (no previous messages)
            try:
                existing_message_count = db.query(DBMessage).filter(DBMessage.conversation_id == conversation.id).count()
                is_new_conversation = existing_message_count == 0
            except Exception:
                is_new_conversation = False
            
            # Save message to database
            saved_message = await self._save_message(message, conversation.id, db)
            print("Message saved to database successfully")

            # Broadcast the patient message to conversation viewers immediately
            try:
                from routers.chat import manager  # Lazy import
                await manager.broadcast_to_conversation(
                    conversation.id,
                    {
                        "type": "message",
                        "message_id": getattr(saved_message, "id", None),
                        "content": message.content,
                        "sender_type": "patient",
                        "timestamp": saved_message.created_at.isoformat() if hasattr(saved_message, "created_at") else datetime.utcnow().isoformat()
                    }
                )
            except Exception as e:
                print(f"Failed to broadcast patient message to conversation: {str(e)}")

            # Broadcast real-time inbox update if this is a new conversation
            if is_new_conversation:
                try:
                    from routers.chat import manager  # Lazy import to avoid circular dependency at module import time
                    await manager.broadcast_to_inbox(
                        tenant_id=message.tenant_id,
                        department_id=message.department_id,
                        message={
                            "type": "conversation_created",
                            "conversation_id": conversation.id,
                            "tenant_id": message.tenant_id,
                            "department_id": message.department_id,
                            "patient_whatsapp_number": patient.whatsapp_number,
                            "patient_name": patient.name,
                            "last_message": message.content,
                            "timestamp": saved_message.created_at.isoformat() if hasattr(saved_message, "created_at") else datetime.utcnow().isoformat()
                        }
                    )
                except Exception as e:
                    print(f"Failed to broadcast inbox update: {str(e)}")

            # Always broadcast an inbox update for message count/preview updates
            try:
                # Only increment unread count if conversation is unassigned
                if conversation.assigned_agent_id is None:
                    # No agent assigned - increment unread count
                    conversation.unread_count = (conversation.unread_count or 0) + 1
                    conversation.updated_at = datetime.utcnow()
                    db.commit()
                    unread_count = conversation.unread_count
                    print(f"📈 UNASSIGNED CONVERSATION: Incremented unread count to {unread_count} for conversation {conversation.id}")
                else:
                    # Agent is assigned - don't increment, use current count
                    unread_count = conversation.unread_count or 0
                    print(f"👤 ASSIGNED CONVERSATION: Agent {conversation.assigned_agent_id} assigned, keeping unread count at {unread_count} for conversation {conversation.id}")

                from routers.chat import manager  # Lazy import
                
                # Broadcast unread count update
                await manager.broadcast_unread_count_update(
                    conversation_id=conversation.id,
                    tenant_id=message.tenant_id,
                    department_id=message.department_id,
                    unread_count=unread_count
                )
                await manager.broadcast_to_inbox(
                    tenant_id=message.tenant_id,
                    department_id=message.department_id,
                    message={
                        "type": "inbox_updated",
                        "conversation_id": conversation.id,
                        "tenant_id": message.tenant_id,
                        "department_id": message.department_id,
                        "last_message": message.content,
                        "message_type": message.message_type,
                        "timestamp": saved_message.created_at.isoformat() if hasattr(saved_message, "created_at") else datetime.utcnow().isoformat(),
                        "unread_count": unread_count
                    }
                )
            except Exception as e:
                print(f"Failed to broadcast inbox message update: {str(e)}")
            
            # Handle AI response if enabled
            ai_response = await self._handle_ai_response(conversation, message.content, db)
            
            if ai_response:
                print("Sending AI response...")
                # Send AI response back to the user
                ai_request = SendMessageRequest(
                    recipient_id=message.sender_id,
                    content=ai_response,
                    message_type="text",
                    tenant_id=message.tenant_id
                )
                
                ai_result = await self.send_message(ai_request)
                print(f"AI response sent: {ai_result}")
                
                # Save AI response to database
                ai_db_message = DBMessage(
                    conversation_id=conversation.id,
                    sender_user_id=None,
                    sender_type="bot",
                    content=ai_response,
                    message_type="text"
                )
                db.add(ai_db_message)
                db.commit()
                print("AI response saved to database")

                # Broadcast AI message to conversation WebSocket subscribers
                try:
                    from routers.chat import manager  # Lazy import
                    await manager.broadcast_to_conversation(
                        conversation.id,
                        {
                            "type": "message",
                            "message_id": getattr(ai_db_message, "id", None),
                            "content": ai_response,
                            "sender_type": "bot",
                            "timestamp": ai_db_message.created_at.isoformat() if hasattr(ai_db_message, "created_at") else datetime.utcnow().isoformat()
                        }
                    )
                except Exception as e:
                    print(f"Failed to broadcast AI message to conversation: {str(e)}")

                # Broadcast inbox update after AI response (updates last message preview) using DB timestamp
                try:
                    # Get current unread count (AI response doesn't affect unread count)
                    unread_count = conversation.unread_count or 0

                    from routers.chat import manager  # Lazy import
                    await manager.broadcast_to_inbox(
                        tenant_id=message.tenant_id,
                        department_id=message.department_id,
                        message={
                            "type": "inbox_updated",
                            "conversation_id": conversation.id,
                            "tenant_id": message.tenant_id,
                            "department_id": message.department_id,
                            "last_message": ai_response,
                            "message_type": "text",
                            "timestamp": ai_db_message.created_at.isoformat() if hasattr(ai_db_message, "created_at") else datetime.utcnow().isoformat(),
                            "unread_count": unread_count
                        }
                    )
                except Exception as e:
                    print(f"Failed to broadcast inbox update after AI response: {str(e)}")
            
            return {
                "status": "success",
                "message": "Message processed successfully",
                "conversation_id": conversation.id,
                "patient_id": patient.whatsapp_number,
                "ai_response_sent": ai_response is not None
            }
            
        except Exception as e:
            print(f"Error processing webhook: {str(e)}")
            import traceback
            traceback.print_exc()
            return {"status": "error", "message": str(e)}
    
    async def _find_tenant_and_department_by_phone_number_id(self, webhook_phone_number_id: str, db: Session) -> tuple[Optional[Tenant], Optional[Department]]:
        """Find tenant and department based on the phone_number_id that received the webhook"""
        
        print(f"Looking for integration with phone_number_id: {webhook_phone_number_id}")
        
        # Debug: Show all integrations
        all_integrations = db.query(Integration).filter(
            Integration.platform == "whatsapp",
            Integration.is_active == True
        ).all()
        print(f"All active WhatsApp integrations:")
        for integration in all_integrations:
            phone_number_id = integration.config.get("phone_number_id") if integration.config else None
            print(f"  ID: {integration.id}, phone_number_id: {phone_number_id}, tenant_id: {integration.tenant_id}")
        
        # Find the integration that matches the webhook's phone_number_id
        for integration in all_integrations:
            if integration.config and integration.config.get("phone_number_id") == webhook_phone_number_id:
                break
        else:
            integration = None
        
        if not integration:
            print(f"No integration found for webhook phone_number_id: {webhook_phone_number_id}")
            return None, None
        
        # Get the tenant and department from the integration
        tenant = db.query(Tenant).filter(Tenant.id == integration.tenant_id).first()
        department = None
        
        if integration.department_id:
            department = db.query(Department).filter(Department.id == integration.department_id).first()
        
        print(f"Found integration: {integration.id}, tenant: {tenant.id if tenant else None}, department: {department.id if department else None}")
        
        return tenant, department
    
    async def _find_tenant_and_department(self, phone_number: str, db: Session) -> tuple[Optional[Tenant], Optional[Department]]:
        """Find tenant and department based on phone number (legacy method)"""
        # This method is kept for backward compatibility
        return await self._find_tenant_and_department_by_phone_number_id(self.phone_number_id, db)
    
    async def _find_or_create_patient(self, message: Message, db: Session) -> Patient:
        """Find or create a patient record"""
        # First, try to find existing patient with same WhatsApp number, tenant, and department
        patient = db.query(Patient).filter(
            Patient.whatsapp_number == message.sender_id,
            Patient.tenant_id == message.tenant_id,
            Patient.department_id == message.department_id
        ).first()
        
        if patient:
            # Update patient name if it has changed
            if patient.name != message.sender_name:
                patient.name = message.sender_name
                db.commit()
                db.refresh(patient)
            return patient
        
        # Check if patient exists with same WhatsApp number but different tenant/department
        existing_patient = db.query(Patient).filter(
            Patient.whatsapp_number == message.sender_id
        ).first()
        
        if existing_patient:
            # If patient exists with different tenant/department, update to match current message
            print(f"Patient {message.sender_id} exists with tenant {existing_patient.tenant_id}, updating to tenant {message.tenant_id}, department {message.department_id}")
            existing_patient.tenant_id = message.tenant_id
            existing_patient.department_id = message.department_id
            existing_patient.name = message.sender_name
            db.commit()
            db.refresh(existing_patient)
            return existing_patient
        
        # Create new patient
        patient = Patient(
            whatsapp_number=message.sender_id,
            tenant_id=message.tenant_id,
            department_id=message.department_id,
            name=message.sender_name,
            is_active=True
        )
        db.add(patient)
        db.commit()
        db.refresh(patient)
        
        return patient
    
    async def _find_or_create_conversation(self, patient: Patient, message: Message, db: Session) -> Conversation:
        """Find or create a conversation"""
        conversation = db.query(Conversation).filter(
            Conversation.patient_whatsapp_number == patient.whatsapp_number,
            Conversation.tenant_id == message.tenant_id,
            Conversation.department_id == message.department_id,
            Conversation.status == "active"
        ).first()
        
        if not conversation:
            conversation = Conversation(
                patient_whatsapp_number=patient.whatsapp_number,
                tenant_id=message.tenant_id,
                department_id=message.department_id,
                status="active"
            )
            db.add(conversation)
            db.commit()
            db.refresh(conversation)
        
        return conversation
    
    async def _save_message(self, message: Message, conversation_id: int, db: Session):
        """Save message to database"""
        print(f"Saving message to database: conversation_id={conversation_id}, content={message.content}")
        
        db_message = DBMessage(
            conversation_id=conversation_id,
            sender_user_id=None,  # Patients don't have user IDs in our system
            sender_type="patient",
            content=message.content,
            message_type=message.message_type,
            whatsapp_message_id=message.whatsapp_message_id  # Add WhatsApp message ID for duplicate detection
        )
        print(f"Created DB message object: {db_message}")
        
        db.add(db_message)
        db.commit()
        db.refresh(db_message)
        print(f"Message saved with ID: {db_message.id}")
        
        # Handle attachments if present
        if message.attachments:
            print(f"Processing {len(message.attachments)} attachments")
            for attachment in message.attachments:
                try:
                    # Download and store attachment
                    stored_attachment = await self.attachment_service.download_and_store_attachment(
                        file_url=attachment.file_url,
                        file_name=attachment.file_name,
                        file_type=attachment.file_type,
                        conversation_id=conversation_id,
                        db=db
                    )
                    
                    if stored_attachment:
                        print(f"Attachment stored: {stored_attachment.original_filename}")
                    else:
                        print(f"Failed to store attachment: {attachment.file_name}")
                        
                except Exception as e:
                    print(f"Error processing attachment {attachment.file_name}: {str(e)}")
        
        return db_message
    
    async def _handle_ai_response(self, conversation: Conversation, user_message: str, db: Session) -> Optional[str]:
        """Handle AI response generation for a conversation"""
        try:
            # Check if AI is enabled for this conversation
            if not conversation.is_ai_enabled:
                print("AI is disabled for this conversation")
                return None
            
            # Get tenant
            tenant = db.query(Tenant).filter(Tenant.id == conversation.tenant_id).first()
            if not tenant:
                print("Tenant not found")
                return None
            
            # Get AI configuration service
            ai_service = AIConfigService(db)
            
            # Get LLM provider
            llm_provider = ai_service.get_ai_provider(conversation.tenant_id, "llm")
            if not llm_provider:
                print("No LLM provider configured for tenant")
                return None
            
            # Get tenant prompt
            tenant_prompt = db.query(TenantPrompt).filter(
                TenantPrompt.tenant_id == conversation.tenant_id
            ).first()
            
            system_prompt = "You are a helpful customer service assistant."
            if tenant_prompt:
                system_prompt = tenant_prompt.system_prompt
                print(f"Using tenant prompt: {system_prompt[:100]}...")
            else:
                print("No tenant prompt found, using default")
            
            # Get conversation history (last 5 messages)
            conversation_history = ""
            previous_messages = db.query(DBMessage).filter(
                DBMessage.conversation_id == conversation.id
            ).order_by(DBMessage.created_at.desc()).limit(5).all()
            
            if previous_messages:
                # Reverse to get chronological order and format conversation history
                for msg in reversed(previous_messages):
                    sender = "User" if msg.sender_type == "patient" else "Assistant"
                    conversation_history += f"{sender}: {msg.content}\n"
                print(f"Conversation history: {conversation_history[:200]}...")
            else:
                print("No conversation history found")
            
            # Get embedding provider and search knowledge base
            embedding_provider = ai_service.get_ai_provider(conversation.tenant_id, "embedding")
            context = "No additional context available."
            
            if embedding_provider:
                # Get all enabled embedding configurations
                embedding_configs = db.query(TenantEmbeddingConfig).filter(
                    TenantEmbeddingConfig.tenant_id == conversation.tenant_id,
                    TenantEmbeddingConfig.is_enabled == True
                ).all()
                
                all_relevant_docs = []
                
                # Search across all enabled embedding providers
                for config in embedding_configs:
                    model = db.query(Model).filter(Model.id == config.model_id).first()
                    if not model:
                        continue
                    
                    # Search knowledge base for this provider
                    vector_service = VectorDBService(db, tenant_id=conversation.tenant_id)
                    relevant_docs = vector_service.search_documents(
                        tenant_id=conversation.tenant_id,
                        provider_name=model.provider_name,
                        model_name=model.name,
                        query=user_message,
                        embeddings=embedding_provider,
                        k=2,  # Get top 2 results per provider
                        tenant_name=tenant.name,
                        enabled_only=True
                    )
                    all_relevant_docs.extend(relevant_docs)
                
                # Combine context from all providers
                if all_relevant_docs:
                    # Sort by score if available and take top 3
                    if all_relevant_docs[0].get('score') is not None:
                        all_relevant_docs.sort(key=lambda x: x.get('score', 0), reverse=True)
                    
                    context_chunks = []
                    for i, doc in enumerate(all_relevant_docs[:3]):  # Take top 3 overall
                        chunk_text = f"Document {i+1}: {doc['content']}"
                        if 'metadata' in doc and doc['metadata'].get('document_name'):
                            chunk_text = f"From {doc['metadata']['document_name']}: {doc['content']}"
                        context_chunks.append(chunk_text)
                    
                    context = "\n\n".join(context_chunks)
                    print(f"Found context: {context[:200]}...")
                else:
                    print("No relevant documents found in knowledge base")
            
            # Generate AI response
            if hasattr(llm_provider, 'generate_response_with_prompt'):
                ai_response = llm_provider.generate_response_with_prompt(
                    system_prompt=system_prompt,
                    user_message=user_message,
                    context=context,
                    conversation_history=conversation_history
                )
            else:
                # Fallback to legacy method
                ai_response = await llm_provider.generate_response(user_message, context)
            
            print(f"Generated AI response: {ai_response[:200]}...")
            return ai_response
            
        except Exception as e:
            print(f"Error generating AI response: {str(e)}")
            import traceback
            traceback.print_exc()
            return None
    
    async def get_phone_numbers_status(self, waba_id: str = None) -> Dict[str, Any]:
        """Get status of phone numbers connected to WhatsApp Business API"""
        try:
            # Use provided waba_id or default to phone_number_id
            account_id = waba_id or self.phone_number_id
            
            # First, get the WhatsApp Business Account ID if not provided
            if not waba_id:
                # Get account info from the phone number ID
                url = f"{self.base_url}/{account_id}"
                headers = {
                    "Authorization": f"Bearer {self.access_token}",
                    "Content-Type": "application/json"
                }
                
                response = requests.get(url, headers=headers)
                if response.status_code == 200:
                    account_data = response.json()
                    # Extract WABA ID from the phone number info
                    waba_id = account_data.get("business_account", {}).get("id")
                    if not waba_id:
                        return {
                            "success": False,
                            "status": "error",
                            "error": "Could not find WhatsApp Business Account ID",
                            "account_id": account_id
                        }
                else:
                    return {
                        "success": False,
                        "status": "error",
                        "error": f"HTTP {response.status_code}: {response.text}",
                        "account_id": account_id
                    }
            
            # Now get phone numbers for the WABA
            url = f"{self.base_url}/{waba_id}/phone_numbers"
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json"
            }
            
            response = requests.get(url, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                print(f"Phone numbers status response: {json.dumps(data, indent=2)}")
                return {
                    "success": True,
                    "status": "connected",
                    "data": data,
                    "phone_numbers": data.get("data", []),
                    "total_count": len(data.get("data", [])),
                    "account_id": waba_id
                }
            else:
                print(f"Error getting phone numbers status: {response.status_code} - {response.text}")
                return {
                    "success": False,
                    "status": "error",
                    "error": f"HTTP {response.status_code}: {response.text}",
                    "account_id": waba_id
                }
                
        except Exception as e:
            print(f"Exception getting phone numbers status: {str(e)}")
            return {
                "success": False,
                "status": "error",
                "error": str(e),
                "account_id": waba_id if 'waba_id' in locals() else account_id if 'account_id' in locals() else None
            }
    
    async def get_single_phone_number_status(self, phone_number_id: str = None) -> Dict[str, Any]:
        """Get status of a single phone number"""
        try:
            # Use provided phone_number_id or default to self.phone_number_id
            target_phone_id = phone_number_id or self.phone_number_id
            
            url = f"{self.base_url}/{target_phone_id}"
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json"
            }
            
            response = requests.get(url, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                print(f"Single phone number status response: {json.dumps(data, indent=2)}")
                return {
                    "success": True,
                    "status": "connected",
                    "data": data,
                    "phone_number": {
                        "id": data.get("id"),
                        "phone_number": data.get("phone_number"),
                        "display_phone_number": data.get("display_phone_number"),
                        "quality_rating": data.get("quality_rating"),
                        "verified_name": data.get("verified_name"),
                        "code_verification_status": data.get("code_verification_status"),
                        "eligible_for_whatsapp_business_api": data.get("eligible_for_whatsapp_business_api"),
                        "status": "CONNECTED"
                    },
                    "account_id": target_phone_id
                }
            else:
                print(f"Error getting single phone number status: {response.status_code} - {response.text}")
                return {
                    "success": False,
                    "status": "error",
                    "error": f"HTTP {response.status_code}: {response.text}",
                    "account_id": target_phone_id
                }
                
        except Exception as e:
            print(f"Exception getting single phone number status: {str(e)}")
            return {
                "success": False,
                "status": "error",
                "error": str(e),
                "account_id": target_phone_id if 'target_phone_id' in locals() else None
            }