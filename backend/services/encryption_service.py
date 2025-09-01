import os
from cryptography.fernet import Fernet
from base64 import b64encode, b64decode
from config.settings import settings
import hashlib

class EncryptionService:
    def __init__(self):
        # Use secret key from settings or generate one
        secret_key = settings.secret_key.encode()
        # Ensure the key is 32 bytes for Fernet
        if len(secret_key) < 32:
            secret_key = secret_key.ljust(32, b'0')
        elif len(secret_key) > 32:
            secret_key = secret_key[:32]
        
        self.cipher = Fernet(b64encode(secret_key))
    
    def encrypt(self, text: str) -> str:
        """Encrypt a string"""
        if not text:
            return ""
        return self.cipher.encrypt(text.encode()).decode()
    
    def decrypt(self, encrypted_text: str) -> str:
        """Decrypt a string"""
        if not encrypted_text:
            return ""
        try:
            return self.cipher.decrypt(encrypted_text.encode()).decode()
        except Exception:
            return ""
    
    def hash_api_key(self, api_key: str) -> str:
        """Create a hash of API key for validation"""
        return hashlib.sha256(api_key.encode()).hexdigest() 