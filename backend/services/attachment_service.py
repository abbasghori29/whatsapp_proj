import os
import requests
import shutil
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from pathlib import Path
import mimetypes
import hashlib
from sqlalchemy.orm import Session
from models.conversation import Message as DBMessage
from models.attachment import Attachment
from config.settings import settings


class AttachmentService:
    """Service for handling file attachments"""
    
    def __init__(self, base_storage_path: str = "attachments"):
        self.base_storage_path = Path(base_storage_path)
        self.base_storage_path.mkdir(exist_ok=True)
        
        # Create subdirectories for different file types
        (self.base_storage_path / "images").mkdir(exist_ok=True)
        (self.base_storage_path / "documents").mkdir(exist_ok=True)
        (self.base_storage_path / "temp").mkdir(exist_ok=True)
    
    async def download_and_store_attachment(
        self,
        file_url: str,
        file_name: str,
        file_type: str,
        conversation_id: int,
        db: Session
    ) -> Optional[Attachment]:
                """Download attachment from WhatsApp and store locally"""
                try:
                    # Check if this is a placeholder URL (media not downloadable)
                    if file_url.startswith("whatsapp://media/"):
                        print(f"Media {file_url} is not downloadable - storing metadata only")
                        
                        # Create attachment record with placeholder info
                        attachment = Attachment(
                            conversation_id=conversation_id,
                            original_filename=file_name,
                            stored_filename=f"placeholder_{file_name}",
                            file_path="",  # No local file
                            file_type=file_type,
                            file_size=0,  # Unknown size
                            download_url=file_url,  # Store the placeholder URL
                            created_at=datetime.now(),
                            expires_at=datetime.now() + timedelta(days=30)
                        )
                        
                        db.add(attachment)
                        db.commit()
                        db.refresh(attachment)
                        
                        print(f"Attachment metadata stored for {file_name}")
                        return attachment
                    
                    # Determine storage directory based on file type
                    if file_type.startswith('image/'):
                        storage_dir = self.base_storage_path / "images"
                    else:
                        storage_dir = self.base_storage_path / "documents"

                    # Create conversation-specific directory
                    conversation_dir = storage_dir / str(conversation_id)
                    conversation_dir.mkdir(exist_ok=True)

                    # Generate unique filename
                    file_hash = hashlib.md5(f"{file_url}{datetime.now().timestamp()}".encode()).hexdigest()[:8]
                    file_extension = Path(file_name).suffix if Path(file_name).suffix else self._get_extension_from_mime(file_type)
                    unique_filename = f"{file_hash}_{file_name}" if not file_extension else f"{file_hash}_{Path(file_name).stem}{file_extension}"

                    local_file_path = conversation_dir / unique_filename

                    # Download file from WhatsApp
                    print(f"Downloading attachment from {file_url}")
                    
                    # Add authorization header for WhatsApp downloads
                    headers = {}
                    if file_url.startswith("https://lookaside.fbsbx.com/whatsapp_business/"):
                        # This is a WhatsApp download URL, we need to get the access token
                        from sqlalchemy import create_engine, text
                        engine = create_engine(settings.database_url)
                        with engine.connect() as conn:
                            result = conn.execute(text("""
                                SELECT access_token FROM integrations 
                                WHERE platform = 'whatsapp' AND is_active = true 
                                LIMIT 1;
                            """))
                            token_result = result.fetchone()
                            if token_result:
                                headers["Authorization"] = f"Bearer {token_result[0]}"
                                print(f"Using access token for download")
                    
                    response = requests.get(file_url, headers=headers, stream=True)
                    response.raise_for_status()

                    # Save file locally
                    with open(local_file_path, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            f.write(chunk)

                    # Get file size
                    file_size = os.path.getsize(local_file_path)

                    # Create attachment record in database
                    attachment = Attachment(
                        conversation_id=conversation_id,
                        original_filename=file_name,
                        stored_filename=unique_filename,
                        file_path=str(local_file_path),
                        file_type=file_type,
                        file_size=file_size,
                        download_url=file_url,
                        created_at=datetime.now(),
                        expires_at=datetime.now() + timedelta(days=30)
                    )

                    db.add(attachment)
                    db.commit()
                    db.refresh(attachment)

                    print(f"Attachment stored successfully: {local_file_path}")
                    return attachment

                except Exception as e:
                    print(f"Error downloading attachment: {str(e)}")
                    return None
    
    def _get_extension_from_mime(self, mime_type: str) -> str:
        """Get file extension from MIME type"""
        extension_map = {
            'application/pdf': '.pdf',
            'application/msword': '.doc',
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document': '.docx',
            'application/vnd.ms-excel': '.xls',
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': '.xlsx',
            'image/jpeg': '.jpg',
            'image/png': '.png',
            'image/gif': '.gif',
            'image/webp': '.webp'
        }
        return extension_map.get(mime_type, '')
    
    async def cleanup_expired_attachments(self, db: Session) -> int:
        """Remove attachments older than 30 days"""
        expired_date = datetime.now() - timedelta(days=30)
        
        # Find expired attachments
        expired_attachments = db.query(Attachment).filter(
            Attachment.created_at < expired_date
        ).all()
        
        deleted_count = 0
        for attachment in expired_attachments:
            try:
                # Delete local file
                if os.path.exists(attachment.file_path):
                    os.remove(attachment.file_path)
                
                # Delete database record
                db.delete(attachment)
                deleted_count += 1
                
            except Exception as e:
                print(f"Error deleting expired attachment {attachment.id}: {str(e)}")
        
        db.commit()
        print(f"Cleaned up {deleted_count} expired attachments")
        return deleted_count
    
    async def get_attachment_info(self, attachment_id: int, db: Session) -> Optional[Dict[str, Any]]:
        """Get attachment information"""
        attachment = db.query(Attachment).filter(Attachment.id == attachment_id).first()
        
        if not attachment:
            return None
        
        return {
            "id": attachment.id,
            "original_filename": attachment.original_filename,
            "stored_filename": attachment.stored_filename,
            "file_path": attachment.file_path,
            "file_type": attachment.file_type,
            "file_size": attachment.file_size,
            "download_url": attachment.download_url,
            "created_at": attachment.created_at,
            "expires_at": attachment.expires_at,
            "exists": os.path.exists(attachment.file_path)
        }
    
    async def get_conversation_attachments(self, conversation_id: int, db: Session) -> list[Dict[str, Any]]:
        """Get all attachments for a conversation"""
        attachments = db.query(Attachment).filter(
            Attachment.conversation_id == conversation_id
        ).all()
        
        return [
            {
                "id": att.id,
                "original_filename": att.original_filename,
                "file_type": att.file_type,
                "file_size": att.file_size,
                "created_at": att.created_at,
                "exists": os.path.exists(att.file_path)
            }
            for att in attachments
        ] 