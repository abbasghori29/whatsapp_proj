from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from models.ai_config import Model, TenantLLMConfig, TenantEmbeddingConfig, APIKey
from models.tenant import Tenant
from services.encryption_service import EncryptionService
from fastapi import HTTPException, status
import requests
import os
from langchain_openai import OpenAI, OpenAIEmbeddings
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from .ai_openai import OpenAIProvider
from .ai_gemini import GeminiProvider
from .openai_embedding import OpenAIEmbeddingProvider
from .google_embedding import GoogleEmbeddingProvider
from services.vector_db import VectorDBService

class AIConfigService:
    
    def __init__(self, db: Session):
        self.db = db
        self.encryption_service = EncryptionService()
    
    def validate_openai_api_key(self, api_key: str, model_name: str = None) -> tuple[bool, str]:
        """Validate OpenAI API key using LangChain"""
        try:
            os.environ["OPENAI_API_KEY"] = api_key
            
            # Test with a simple embedding call
            embeddings = OpenAIEmbeddings()
            embeddings.embed_query("test")
            
            # Clean up
            del os.environ["OPENAI_API_KEY"]
            
            return True, "API key is valid"
            
        except Exception as e:
            # Clean up on error
            del os.environ["OPENAI_API_KEY"]
            
            error_msg = str(e)
            if "auth" in error_msg.lower() or "invalid" in error_msg.lower():
                return False, "Invalid API key"
            elif "rate limit" in error_msg.lower():
                return False, "Rate limit exceeded"
            elif "quota" in error_msg.lower():
                return False, "Quota exceeded"
            else:
                return False, f"Validation error: {error_msg}"
    
    def validate_google_api_key(self, api_key: str, model_name: str = "gemini-2.0-flash") -> tuple[bool, str]:
        """Validate Google API key using LangChain"""
        try:
            os.environ["GOOGLE_API_KEY"] = api_key
            
            # Test with a simple embedding call
            embeddings = GoogleGenerativeAIEmbeddings(model="models/embedding-001")
            embeddings.embed_query("test")
            
            # Clean up
            del os.environ["GOOGLE_API_KEY"]
            
            return True, "API key is valid"
            
        except Exception as e:
            # Clean up on error
            del os.environ["GOOGLE_API_KEY"]
            
            error_msg = str(e)
            if "authentication" in error_msg.lower() or "invalid" in error_msg.lower():
                return False, "Invalid API key"
            elif "rate limit" in error_msg.lower():
                return False, "Rate limit exceeded"
            elif "quota" in error_msg.lower():
                return False, "Quota exceeded"
            else:
                return False, f"Validation error: {error_msg}"
    
    def validate_api_key(self, provider_name: str, api_key: str, model_name: str = None) -> tuple[bool, str]:
        """Validate API key for a specific provider using LangChain"""
        if provider_name == "OpenAI":
            return self.validate_openai_api_key(api_key, model_name)
        elif provider_name == "Google":
            return self.validate_google_api_key(api_key, model_name)
        return False, f"Unknown provider: {provider_name}"
    
    def enable_llm_config(self, config_id: int) -> TenantLLMConfig:
        """Enable LLM configuration and disable others"""
        config = self.db.query(TenantLLMConfig).filter(TenantLLMConfig.id == config_id).first()
        if not config:
            raise HTTPException(status_code=404, detail="LLM configuration not found")
        
        model = self.db.query(Model).filter(Model.id == config.model_id).first()
        if not model:
            raise HTTPException(status_code=404, detail="Model not found")
        
        # Get API key from APIKey table
        api_key_record = self.db.query(APIKey).filter(
            APIKey.tenant_id == config.tenant_id,
            APIKey.model_id == config.model_id,
            APIKey.is_active == True
        ).first()
        
        if not api_key_record:
            raise HTTPException(status_code=400, detail="No active API key found for this model")
        
        api_key = self.encryption_service.decrypt(api_key_record.api_key)
        
        is_valid, error_message = self.validate_api_key(model.provider_name, api_key, model.name)
        if not is_valid:
            raise HTTPException(status_code=400, detail=f"API key validation failed: {error_message}")
        
        # Disable all other LLM configs for this tenant
        self.db.query(TenantLLMConfig).filter(
            TenantLLMConfig.tenant_id == config.tenant_id,
            TenantLLMConfig.id != config_id
        ).update({"is_enabled": False})
        
        # Enable this config
        config.is_enabled = True
        self.db.commit()
        self.db.refresh(config)
        
        return config
    
    def enable_embedding_config(self, config_id: int) -> TenantEmbeddingConfig:
        """Enable embedding configuration and disable others"""
        config = self.db.query(TenantEmbeddingConfig).filter(TenantEmbeddingConfig.id == config_id).first()
        if not config:
            raise HTTPException(status_code=404, detail="Embedding configuration not found")
        
        model = self.db.query(Model).filter(Model.id == config.model_id).first()
        if not model:
            raise HTTPException(status_code=404, detail="Model not found")
        
        # Get API key from APIKey table
        api_key_record = self.db.query(APIKey).filter(
            APIKey.tenant_id == config.tenant_id,
            APIKey.model_id == config.model_id,
            APIKey.is_active == True
        ).first()
        
        if not api_key_record:
            raise HTTPException(status_code=400, detail="No active API key found for this model")
        
        api_key = self.encryption_service.decrypt(api_key_record.api_key)
        
        is_valid, error_message = self.validate_api_key(model.provider_name, api_key, model.name)
        if not is_valid:
            raise HTTPException(status_code=400, detail=f"API key validation failed: {error_message}")
        
        # Check if there are any documents in the knowledge base using a different provider
        # NOTE: Removed restrictive check to allow free switching between providers
        # Users can manage their own data and decide when to switch
        current_enabled_config = self.db.query(TenantEmbeddingConfig).filter(
            TenantEmbeddingConfig.tenant_id == config.tenant_id,
            TenantEmbeddingConfig.is_enabled == True
        ).first()
        
        # Just log the change for user awareness
        if current_enabled_config:
            current_model = self.db.query(Model).filter(Model.id == current_enabled_config.model_id).first()
            if current_model and current_model.provider_name != model.provider_name:
                from models.knowledge_base import KnowledgeBase
                existing_docs = self.db.query(KnowledgeBase).filter(
                    KnowledgeBase.tenant_id == config.tenant_id,
                    KnowledgeBase.embedding_provider_name == current_model.provider_name
                ).count()
                
                if existing_docs > 0:
                    print(f"⚠️  WARNING: Switching from {current_model.provider_name} to {model.provider_name} while {existing_docs} documents exist.")
                    print(f"   Documents processed with {current_model.provider_name} may not be searchable with {model.provider_name}.")
                    print(f"   Consider re-uploading documents if you need them searchable with the new provider.")
        
        # Create Pinecone index for the new provider if it doesn't exist
        vector_service = VectorDBService(self.db, tenant_id=config.tenant_id)
        tenant = self.db.query(Tenant).filter(Tenant.id == config.tenant_id).first()
        vector_service.get_tenant_provider_index(
            tenant_id=config.tenant_id,
            provider_name=model.provider_name,
            model_name=model.name,
            tenant_name=tenant.name if tenant else None
        )
        
        # Disable all other embedding configs for this tenant
        self.db.query(TenantEmbeddingConfig).filter(
            TenantEmbeddingConfig.tenant_id == config.tenant_id,
            TenantEmbeddingConfig.id != config_id
        ).update({"is_enabled": False})
        
        # Enable this config
        config.is_enabled = True
        self.db.commit()
        self.db.refresh(config)
        
        return config
    
    def get_tenant_llm_configs(self, tenant_id: int) -> List[Dict[str, Any]]:
        """Get all LLM configurations for a tenant with comprehensive details"""
        configs = self.db.query(TenantLLMConfig).filter(
            TenantLLMConfig.tenant_id == tenant_id
        ).all()
        
        result = []
        for config in configs:
            # Get model details
            model = self.db.query(Model).filter(Model.id == config.model_id).first()
            if not model:
                continue
            
            # Get API key status
            api_key_record = self.db.query(APIKey).filter(
                APIKey.tenant_id == tenant_id,
                APIKey.model_id == config.model_id,
                APIKey.is_active == True
            ).first()
            
            config_data = {
                "id": config.id,
                "tenant_id": config.tenant_id,
                "model_id": config.model_id,
                "is_enabled": config.is_enabled,
                "temperature": float(config.temperature) if config.temperature else 0.7,
                "created_at": config.created_at,
                "updated_at": config.updated_at,
                "model": {
                    "id": model.id,
                    "name": model.name,
                    "provider_name": model.provider_name,
                    "model_type": model.model_type
                },
                "has_api_key": api_key_record is not None,
                "api_key_status": "active" if api_key_record else "missing"
            }
            result.append(config_data)
        
        return result
    
    def get_tenant_embedding_configs(self, tenant_id: int) -> List[Dict[str, Any]]:
        """Get all embedding configurations for a tenant with comprehensive details"""
        configs = self.db.query(TenantEmbeddingConfig).filter(
            TenantEmbeddingConfig.tenant_id == tenant_id
        ).all()
        
        result = []
        for config in configs:
            # Get model details
            model = self.db.query(Model).filter(Model.id == config.model_id).first()
            if not model:
                continue
            
            # Get API key status
            api_key_record = self.db.query(APIKey).filter(
                APIKey.tenant_id == tenant_id,
                APIKey.model_id == config.model_id,
                APIKey.is_active == True
            ).first()
            
            config_data = {
                "id": config.id,
                "tenant_id": config.tenant_id,
                "model_id": config.model_id,
                "is_enabled": config.is_enabled,
                "created_at": config.created_at,
                "updated_at": config.updated_at,
                "model": {
                    "id": model.id,
                    "name": model.name,
                    "provider_name": model.provider_name,
                    "model_type": model.model_type
                },
                "has_api_key": api_key_record is not None,
                "api_key_status": "active" if api_key_record else "missing"
            }
            result.append(config_data)
        
        return result
    

    

    
    def get_ai_provider(self, tenant_id: int, provider_type: str = "llm"):
        """Get AI provider instance for a tenant using LangChain"""
        if provider_type == "llm":
            config = self.db.query(TenantLLMConfig).filter(
                TenantLLMConfig.tenant_id == tenant_id,
                TenantLLMConfig.is_enabled == True
            ).first()
            if not config:
                return None
            
            model = self.db.query(Model).filter(Model.id == config.model_id).first()
            if not model:
                return None
            
            # Get API key from APIKey table
            api_key_record = self.db.query(APIKey).filter(
                APIKey.tenant_id == tenant_id,
                APIKey.model_id == config.model_id,
                APIKey.is_active == True
            ).first()
            
            if not api_key_record:
                return None
            
            api_key = self.encryption_service.decrypt(api_key_record.api_key)
            
            if model.provider_name == "OpenAI":
                provider = OpenAIProvider(
                    api_key=api_key,
                    model_name=model.name,
                    temperature=float(config.temperature)
                )
                return provider
            elif model.provider_name == "Google":
                provider = GeminiProvider(
                    api_key=api_key,
                    model_name=model.name,
                    temperature=float(config.temperature)
                )
                return provider
        
        elif provider_type == "embedding":
            config = self.db.query(TenantEmbeddingConfig).filter(
                TenantEmbeddingConfig.tenant_id == tenant_id,
                TenantEmbeddingConfig.is_enabled == True
            ).first()
            if not config:
                return None
            
            model = self.db.query(Model).filter(Model.id == config.model_id).first()
            if not model:
                return None
            
            # Get API key from APIKey table
            api_key_record = self.db.query(APIKey).filter(
                APIKey.tenant_id == tenant_id,
                APIKey.model_id == config.model_id,
                APIKey.is_active == True
            ).first()
            
            if not api_key_record:
                return None
            
            api_key = self.encryption_service.decrypt(api_key_record.api_key)
            
            # Return the actual langchain embedding objects for compatibility with VectorDB
            if model.provider_name == "OpenAI":
                os.environ["OPENAI_API_KEY"] = api_key
                return OpenAIEmbeddings(model=model.name)
            elif model.provider_name == "Google":
                # Use our custom GoogleEmbeddingProvider to get correct dimensions
                return GoogleEmbeddingProvider(api_key, model.name)
        
        return None 