import os
import requests
import mimetypes
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
import json


class MediaUploadService:
    """Service for uploading media files to WhatsApp Business API"""
    
    def __init__(self, access_token: str, phone_number_id: str):
        self.access_token = access_token
        self.phone_number_id = phone_number_id
        self.base_url = "https://graph.facebook.com/v20.0"
    
    async def upload_media_file(self, file_path: str, file_name: str, file_type: str) -> Dict[str, Any]:
        """Upload a media file to WhatsApp Business API"""
        try:
            # Check if file exists
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"File not found: {file_path}")
            
            # Get file size
            file_size = os.path.getsize(file_path)
            
            # Prepare upload URL
            upload_url = f"{self.base_url}/{self.phone_number_id}/media"
            
            # Prepare headers (no Content-Type for multipart)
            headers = {
                "Authorization": f"Bearer {self.access_token}"
            }
            
            # Prepare multipart form data
            with open(file_path, "rb") as file:
                # Create form data with both file and parameters
                form_data = {
                    "messaging_product": (None, "whatsapp"),
                    "type": (None, self._get_whatsapp_media_type(file_type)),
                    "file": (file_name, file, file_type)
                }
                
                # Upload file
                print(f"Uploading {file_name} to WhatsApp...")
                print(f"URL: {upload_url}")
                print(f"Headers: {headers}")
                print(f"Form data keys: {list(form_data.keys())}")
                response = requests.post(upload_url, headers=headers, files=form_data)
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Media uploaded successfully: {result.get('id')}")
                return {
                    "success": True,
                    "media_id": result.get("id"),
                    "file_name": file_name,
                    "file_type": file_type,
                    "file_size": file_size
                }
            else:
                print(f"❌ Upload failed: {response.status_code} - {response.text}")
                return {
                    "success": False,
                    "error": f"Upload failed: {response.status_code}",
                    "response": response.text
                }
                
        except Exception as e:
            print(f"❌ Error uploading media: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _get_whatsapp_media_type(self, mime_type: str) -> str:
        """Convert MIME type to WhatsApp media type"""
        media_type_map = {
            # Images
            "image/jpeg": "image",
            "image/jpg": "image", 
            "image/png": "image",
            "image/gif": "image",
            "image/webp": "image",
            
            # Documents
            "application/pdf": "document",
            "application/msword": "document",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "document",
            "application/vnd.ms-excel": "document",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "document",
            "text/plain": "document",
            "text/csv": "document",
            
            # Videos
            "video/mp4": "video",
            "video/avi": "video",
            "video/mov": "video",
            "video/wmv": "video",
            "video/flv": "video",
            "video/webm": "video",
            
            # Audio
            "audio/mp3": "audio",
            "audio/wav": "audio",
            "audio/ogg": "audio",
            "audio/m4a": "audio"
        }
        
        return media_type_map.get(mime_type, "document")
    
    async def upload_multiple_files(self, files: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Upload multiple media files"""
        results = []
        
        for file_info in files:
            file_path = file_info.get("file_path")
            file_name = file_info.get("file_name")
            file_type = file_info.get("file_type")
            
            if file_path and file_name and file_type:
                result = await self.upload_media_file(file_path, file_name, file_type)
                results.append(result)
            else:
                results.append({
                    "success": False,
                    "error": "Missing required file information"
                })
        
        return results
    
    def validate_file_type(self, file_type: str) -> bool:
        """Validate if file type is supported by WhatsApp"""
        supported_types = [
            # Images
            "image/jpeg", "image/jpg", "image/png", "image/gif", "image/webp",
            # Documents
            "application/pdf", "application/msword", 
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/vnd.ms-excel", 
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "text/plain", "text/csv",
            # Videos
            "video/mp4", "video/avi", "video/mov", "video/wmv", "video/flv", "video/webm",
            # Audio
            "audio/mp3", "audio/wav", "audio/ogg", "audio/m4a"
        ]
        
        return file_type in supported_types
    
    def detect_file_type(self, file_path: str, file_name: str) -> str:
        """Auto-detect file type from file extension and content"""
        try:
            # First try to detect from file extension
            file_extension = Path(file_name).suffix.lower()
            
            # Extension to MIME type mapping
            extension_map = {
                # Images
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg", 
                ".png": "image/png",
                ".gif": "image/gif",
                ".webp": "image/webp",
                
                # Documents
                ".pdf": "application/pdf",
                ".doc": "application/msword",
                ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ".xls": "application/vnd.ms-excel",
                ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                ".txt": "text/plain",
                ".csv": "text/csv",
                
                # Videos
                ".mp4": "video/mp4",
                ".avi": "video/avi",
                ".mov": "video/mov",
                ".wmv": "video/wmv",
                ".flv": "video/flv",
                ".webm": "video/webm",
                
                # Audio
                ".mp3": "audio/mp3",
                ".wav": "audio/wav",
                ".ogg": "audio/ogg",
                ".m4a": "audio/m4a"
            }
            
            # Check if we can detect from extension
            if file_extension in extension_map:
                detected_type = extension_map[file_extension]
                print(f"📁 Detected from extension '{file_extension}': {detected_type}")
                return detected_type
            
            # If extension detection fails, try to detect from file content
            print(f"🔍 Extension '{file_extension}' not recognized, analyzing file content...")
            
            # Read first few bytes to detect file signature
            with open(file_path, 'rb') as f:
                header = f.read(16)  # Read first 16 bytes
                
                # File signature detection
                if header.startswith(b'%PDF'):
                    print("📄 Detected PDF from file signature")
                    return "application/pdf"
                elif header.startswith(b'\xff\xd8\xff'):
                    print("🖼️ Detected JPEG from file signature")
                    return "image/jpeg"
                elif header.startswith(b'\x89PNG\r\n\x1a\n'):
                    print("🖼️ Detected PNG from file signature")
                    return "image/png"
                elif header.startswith(b'GIF87a') or header.startswith(b'GIF89a'):
                    print("🖼️ Detected GIF from file signature")
                    return "image/gif"
                elif header.startswith(b'PK\x03\x04'):
                    # ZIP-based formats (DOCX, XLSX, etc.)
                    print("📦 Detected ZIP-based format, checking for Office documents...")
                    # This is a simplified check - in practice you might want more sophisticated detection
                    if file_name.lower().endswith('.docx'):
                        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                    elif file_name.lower().endswith('.xlsx'):
                        return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    else:
                        return "application/zip"  # Generic ZIP
                elif header.startswith(b'ID3') or header.startswith(b'\xff\xfb') or header.startswith(b'\xff\xf3'):
                    print("🎵 Detected MP3 from file signature")
                    return "audio/mp3"
                elif header.startswith(b'RIFF') and header[8:12] == b'WAVE':
                    print("🎵 Detected WAV from file signature")
                    return "audio/wav"
                else:
                    print(f"❓ Unknown file signature: {header[:8].hex()}")
                    return None
                    
        except Exception as e:
            print(f"❌ Error detecting file type: {str(e)}")
            return None
    
    def get_file_size_limit(self, file_type: str) -> int:
        """Get file size limit for WhatsApp media types"""
        limits = {
            "image": 5 * 1024 * 1024,  # 5MB
            "document": 100 * 1024 * 1024,  # 100MB
            "video": 16 * 1024 * 1024,  # 16MB
            "audio": 16 * 1024 * 1024   # 16MB
        }
        
        whatsapp_type = self._get_whatsapp_media_type(file_type)
        return limits.get(whatsapp_type, 100 * 1024 * 1024)  # Default 100MB 