from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from models.ai_config import TenantVectorDBConfig
from models.tenant import Tenant
from services.encryption_service import EncryptionService
from fastapi import HTTPException, status
from pinecone import Pinecone

class VectorDBConfigService:
    
    def __init__(self, db: Session):
        self.db = db
        self.encryption_service = EncryptionService()
    
    def validate_pinecone_api_key(self, api_key: str) -> tuple[bool, str]:
        """Validate Pinecone API key"""
        try:
            pc = Pinecone(api_key=api_key)
            # Try to list indexes to validate the API key
            indexes = pc.list_indexes()
            return True, "API key is valid"
        except Exception as e:
            error_msg = str(e)
            if "auth" in error_msg.lower() or "invalid" in error_msg.lower():
                return False, "Invalid API key"
            elif "rate limit" in error_msg.lower():
                return False, "Rate limit exceeded"
            elif "quota" in error_msg.lower():
                return False, "Quota exceeded"
            else:
                return False, f"Validation error: {error_msg}"
    
    def create_tenant_pinecone_config(self, tenant_id: int, api_key: str) -> TenantVectorDBConfig:
        """Create a new tenant Pinecone configuration"""
        
        # Validate API key
        is_valid, message = self.validate_pinecone_api_key(api_key)
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid API key: {message}"
            )
        
        # Check if tenant already has a Pinecone config
        existing_config = self.db.query(TenantVectorDBConfig).filter(
            TenantVectorDBConfig.tenant_id == tenant_id
        ).first()
        
        if existing_config:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tenant already has a Pinecone configuration"
            )
        
        # Encrypt API key
        encrypted_api_key = self.encryption_service.encrypt(api_key)
        
        # Create new configuration
        config = TenantVectorDBConfig(
            tenant_id=tenant_id,
            pinecone_api_key=encrypted_api_key
        )
        
        self.db.add(config)
        self.db.commit()
        self.db.refresh(config)
        
        return config
    
    def get_tenant_pinecone_config(self, tenant_id: int) -> Optional[Dict[str, Any]]:
        """Get tenant Pinecone configuration with decrypted API key"""
        config = self.db.query(TenantVectorDBConfig).filter(
            TenantVectorDBConfig.tenant_id == tenant_id
        ).first()
        
        if not config:
            return None
        
        # Decrypt API key
        decrypted_api_key = None
        if config.pinecone_api_key:
            try:
                decrypted_api_key = self.encryption_service.decrypt(config.pinecone_api_key)
            except Exception:
                decrypted_api_key = None
        
        return {
            "id": config.id,
            "tenant_id": config.tenant_id,
            "api_key": decrypted_api_key,
            "created_at": config.created_at,
            "updated_at": config.updated_at
        }
    
    def update_tenant_pinecone_config(self, tenant_id: int, api_key: str) -> TenantVectorDBConfig:
        """Update tenant Pinecone configuration"""
        config = self.db.query(TenantVectorDBConfig).filter(
            TenantVectorDBConfig.tenant_id == tenant_id
        ).first()
        
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tenant Pinecone configuration not found"
            )
        
        # Validate API key
        is_valid, message = self.validate_pinecone_api_key(api_key)
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid API key: {message}"
            )
        
        # Encrypt and update API key
        config.pinecone_api_key = self.encryption_service.encrypt(api_key)
        
        self.db.commit()
        self.db.refresh(config)
        
        return config
    
    def delete_tenant_pinecone_config(self, tenant_id: int) -> bool:
        """Delete tenant Pinecone configuration"""
        config = self.db.query(TenantVectorDBConfig).filter(
            TenantVectorDBConfig.tenant_id == tenant_id
        ).first()
        
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tenant Pinecone configuration not found"
            )
        
        self.db.delete(config)
        self.db.commit()
        
        return True
    
    def get_tenant_pinecone_api_key(self, tenant_id: int) -> Optional[str]:
        """Get decrypted Pinecone API key for a tenant"""
        config = self.db.query(TenantVectorDBConfig).filter(
            TenantVectorDBConfig.tenant_id == tenant_id
        ).first()
        
        if not config or not config.pinecone_api_key:
            return None
        
        try:
            return self.encryption_service.decrypt(config.pinecone_api_key)
        except Exception:
            return None
    
    def has_tenant_pinecone_config(self, tenant_id: int) -> bool:
        """Check if tenant has Pinecone configuration"""
        config = self.db.query(TenantVectorDBConfig).filter(
            TenantVectorDBConfig.tenant_id == tenant_id
        ).first()
        return config is not None and config.pinecone_api_key is not None 