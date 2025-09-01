from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from models.ai_config import APIKey, Model, TenantLLMConfig, TenantEmbeddingConfig, TenantPrompt
from models.tenant import Tenant
from schemas.ai_config import (
    LLMConfigCreate, LLMConfigResponse,
    EmbeddingConfigCreate, EmbeddingConfigResponse,
    ProviderWithModels, ModelCreate, ModelResponse,
    APIKeyCreate, APIKeyUpdate, APIKeyResponse,
    PromptCreate, PromptUpdate, PromptResponse
)
from services.ai_config_service import AIConfigService
from core.database import get_db
from services.logging_service import app_logger

router = APIRouter()



@router.get("/providers", response_model=List[ProviderWithModels])
def get_available_providers(db: Session = Depends(get_db)):
    """Get all available AI providers with their models"""
    # Get all models grouped by provider
    models = db.query(Model).filter(Model.is_active == True).all()
    
    # Group models by provider
    providers_dict = {}
    for model in models:
        if model.provider_name not in providers_dict:
            providers_dict[model.provider_name] = []
        providers_dict[model.provider_name].append(model)
    
    # Convert to response format
    providers = []
    for provider_name, provider_models in providers_dict.items():
        providers.append(ProviderWithModels(
            provider_name=provider_name,
            models=provider_models
        ))
    
    return providers



@router.get("/models", response_model=List[ModelResponse])
def get_models(db: Session = Depends(get_db)):
    """Get all models"""
    models = db.query(Model).filter(Model.is_active == True).all()
    return models

@router.get("/models/{model_id}", response_model=ModelResponse)
def get_model(model_id: int, db: Session = Depends(get_db)):
    """Get a specific model"""
    model = db.query(Model).filter(Model.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    return model

@router.post("/models", response_model=ModelResponse)
def create_model(model: ModelCreate, db: Session = Depends(get_db)):
    """Create a new model"""
    # Check if model name already exists
    existing_model = db.query(Model).filter(Model.name == model.name).first()
    if existing_model:
        raise HTTPException(status_code=400, detail="Model name already exists")
    
    # Validate model type
    valid_types = ["llm", "embedding"]
    if model.model_type not in valid_types:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid model type. Must be one of: {', '.join(valid_types)}"
        )
    
    new_model = Model(**model.dict())
    db.add(new_model)
    db.commit()
    db.refresh(new_model)
    
    app_logger.log_api_request("POST", "/ai-config/models", extra={"model_id": new_model.id})
    return new_model

@router.delete("/models/{model_id}")
def delete_model(model_id: int, db: Session = Depends(get_db)):
    """Delete a model (soft delete)"""
    model = db.query(Model).filter(Model.id == model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    # Check if model is being used by any API keys
    api_keys_count = db.query(APIKey).filter(APIKey.model_id == model_id, APIKey.is_active == True).count()
    if api_keys_count > 0:
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot delete model. It is being used by {api_keys_count} active API key(s)"
        )
    
    # Check if model is being used by any LLM configurations
    llm_configs_count = db.query(TenantLLMConfig).filter(TenantLLMConfig.model_id == model_id).count()
    if llm_configs_count > 0:
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot delete model. It is being used by {llm_configs_count} LLM configuration(s)"
        )
    
    # Check if model is being used by any embedding configurations
    embedding_configs_count = db.query(TenantEmbeddingConfig).filter(TenantEmbeddingConfig.model_id == model_id).count()
    if embedding_configs_count > 0:
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot delete model. It is being used by {embedding_configs_count} embedding configuration(s)"
        )
    
    # Soft delete the model
    model.is_active = False
    db.commit()
    
    app_logger.log_api_request("DELETE", f"/ai-config/models/{model_id}", extra={"model_id": model_id})
    return {"message": "Model deleted successfully"}

@router.get("/api-keys/{tenant_id}", response_model=List[APIKeyResponse])
def get_tenant_api_keys(tenant_id: int, db: Session = Depends(get_db)):
    """Get all API keys for a tenant"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    api_keys = db.query(APIKey).filter(APIKey.tenant_id == tenant_id).all()
    return api_keys

@router.post("/api-keys", response_model=APIKeyResponse)
def create_api_key(api_key: APIKeyCreate, db: Session = Depends(get_db)):
    """Create a new API key for a tenant"""
    tenant = db.query(Tenant).filter(Tenant.id == api_key.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=400, detail="Tenant not found")
    
    # Validate model exists
    model = db.query(Model).filter(Model.id == api_key.model_id, Model.is_active == True).first()
    if not model:
        raise HTTPException(status_code=400, detail="Model not found")
    
    # Check if API key already exists for this tenant and model
    existing_key = db.query(APIKey).filter(
        APIKey.tenant_id == api_key.tenant_id,
        APIKey.model_id == api_key.model_id,
        APIKey.is_active == True
    ).first()
    
    if existing_key:
        raise HTTPException(status_code=400, detail="API key already exists for this tenant and model")
    
    # Encrypt the API key before storing
    from services.encryption_service import EncryptionService
    encryption_service = EncryptionService()
    encrypted_api_key = encryption_service.encrypt(api_key.api_key)
    
    # Create new API key with encrypted value
    new_api_key = APIKey(
        tenant_id=api_key.tenant_id,
        model_id=api_key.model_id,
        api_key=encrypted_api_key
    )
    
    db.add(new_api_key)
    db.commit()
    db.refresh(new_api_key)
    
    app_logger.log_api_request("POST", "/ai-config/api-keys", extra={"api_key_id": new_api_key.id, "tenant_id": api_key.tenant_id})
    return new_api_key

@router.put("/api-keys/{api_key_id}", response_model=APIKeyResponse)
def update_api_key(api_key_id: int, api_key_update: APIKeyUpdate, db: Session = Depends(get_db)):
    """Update an API key"""
    existing_key = db.query(APIKey).filter(APIKey.id == api_key_id).first()
    if not existing_key:
        raise HTTPException(status_code=404, detail="API key not found")
    
    # Update fields
    update_data = api_key_update.dict(exclude_unset=True)
    
    # Handle API key encryption if it's being updated
    if "api_key" in update_data:
        from services.encryption_service import EncryptionService
        encryption_service = EncryptionService()
        update_data["api_key"] = encryption_service.encrypt(update_data["api_key"])
    
    for field, value in update_data.items():
        setattr(existing_key, field, value)
    
    db.commit()
    db.refresh(existing_key)
    
    app_logger.log_api_request("PUT", f"/ai-config/api-keys/{api_key_id}", extra={"api_key_id": api_key_id})
    return existing_key

@router.delete("/api-keys/{api_key_id}")
def delete_api_key(api_key_id: int, db: Session = Depends(get_db)):
    """Delete an API key"""
    existing_key = db.query(APIKey).filter(APIKey.id == api_key_id).first()
    if not existing_key:
        raise HTTPException(status_code=404, detail="API key not found")
    
    db.delete(existing_key)
    db.commit()
    
    app_logger.log_api_request("DELETE", f"/ai-config/api-keys/{api_key_id}", extra={"api_key_id": api_key_id})
    return {"message": "API key deleted successfully"}

@router.get("/tenant/{tenant_id}/llm-configs")
def get_tenant_llm_configs(tenant_id: int, db: Session = Depends(get_db)):
    """Get all LLM configurations for a tenant"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    ai_service = AIConfigService(db)
    return ai_service.get_tenant_llm_configs(tenant_id)

@router.get("/tenant/{tenant_id}/embedding-configs")
def get_tenant_embedding_configs(tenant_id: int, db: Session = Depends(get_db)):
    """Get all embedding configurations for a tenant"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    ai_service = AIConfigService(db)
    return ai_service.get_tenant_embedding_configs(tenant_id)

@router.post("/llm", response_model=LLMConfigResponse)
def create_llm_config(config: LLMConfigCreate, db: Session = Depends(get_db)):
    """Create a new LLM configuration for a tenant"""
    # Validate model exists and is LLM type
    model = db.query(Model).filter(Model.id == config.model_id, Model.is_active == True).first()
    if not model:
        raise HTTPException(status_code=400, detail="Model not found")
    if model.model_type != "llm":
        raise HTTPException(status_code=400, detail="Model must be of type 'llm'")
    
    # Create LLM config (always disabled by default)
    llm_config = TenantLLMConfig(
        tenant_id=config.tenant_id,
        model_id=config.model_id,
        temperature=config.temperature,
        is_enabled=False
    )
    
    db.add(llm_config)
    db.commit()
    db.refresh(llm_config)
    
    app_logger.log_api_request("POST", "/ai-config/llm", extra={"config_id": llm_config.id, "tenant_id": config.tenant_id})
    return llm_config

@router.post("/embedding", response_model=EmbeddingConfigResponse)
def create_embedding_config(config: EmbeddingConfigCreate, db: Session = Depends(get_db)):
    """Create a new embedding configuration for a tenant"""
    # Validate model exists and is embedding type
    model = db.query(Model).filter(Model.id == config.model_id, Model.is_active == True).first()
    if not model:
        raise HTTPException(status_code=400, detail="Model not found")
    if model.model_type != "embedding":
        raise HTTPException(status_code=400, detail="Model must be of type 'embedding'")
    
    # Create embedding config (always disabled by default)
    embedding_config = TenantEmbeddingConfig(
        tenant_id=config.tenant_id,
        model_id=config.model_id,
        is_enabled=False
    )
    
    db.add(embedding_config)
    db.commit()
    db.refresh(embedding_config)
    
    app_logger.log_api_request("POST", "/ai-config/embedding", extra={"config_id": embedding_config.id, "tenant_id": config.tenant_id})
    return embedding_config

@router.put("/llm/{config_id}/enable", response_model=LLMConfigResponse)
def enable_llm_config(config_id: int, skip_validation: bool = True, db: Session = Depends(get_db)):
    """Enable an LLM configuration"""
    if skip_validation:
        # Skip validation - just enable the config
        config = db.query(TenantLLMConfig).filter(TenantLLMConfig.id == config_id).first()
        if not config:
            raise HTTPException(status_code=404, detail="LLM configuration not found")
        
        config.is_enabled = True
        db.commit()
        db.refresh(config)
        
        app_logger.log_api_request("PUT", f"/ai-config/llm/{config_id}/enable", extra={"config_id": config_id, "skip_validation": True})
        return config
    else:
        # Use service with validation
        ai_service = AIConfigService(db)
        llm_config = ai_service.enable_llm_config(config_id)
        
        app_logger.log_api_request("PUT", f"/ai-config/llm/{config_id}/enable", extra={"config_id": config_id})
        return llm_config

@router.put("/llm/{config_id}/disable", response_model=LLMConfigResponse)
def disable_llm_config(config_id: int, db: Session = Depends(get_db)):
    """Disable an LLM configuration"""
    config = db.query(TenantLLMConfig).filter(TenantLLMConfig.id == config_id).first()
    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found")
    
    config.is_enabled = False
    db.commit()
    db.refresh(config)
    
    app_logger.log_api_request("PUT", f"/ai-config/llm/{config_id}/disable", extra={"config_id": config_id})
    return config

@router.put("/embedding/{config_id}/enable", response_model=EmbeddingConfigResponse)
def enable_embedding_config(config_id: int, skip_validation: bool = True, db: Session = Depends(get_db)):
    """Enable an embedding configuration"""
    if skip_validation:
        # Skip validation - just enable the config
        config = db.query(TenantEmbeddingConfig).filter(TenantEmbeddingConfig.id == config_id).first()
        if not config:
            raise HTTPException(status_code=404, detail="Embedding configuration not found")
        
        config.is_enabled = True
        db.commit()
        db.refresh(config)
        
        app_logger.log_api_request("PUT", f"/ai-config/embedding/{config_id}/enable", extra={"config_id": config_id, "skip_validation": True})
        return config
    else:
        # Use service with validation
        ai_service = AIConfigService(db)
        embedding_config = ai_service.enable_embedding_config(config_id)
        
        app_logger.log_api_request("PUT", f"/ai-config/embedding/{config_id}/enable", extra={"config_id": config_id})
        return embedding_config

@router.put("/embedding/{config_id}/disable", response_model=EmbeddingConfigResponse)
def disable_embedding_config(config_id: int, db: Session = Depends(get_db)):
    """Disable an embedding configuration"""
    config = db.query(TenantEmbeddingConfig).filter(TenantEmbeddingConfig.id == config_id).first()
    if not config:
        raise HTTPException(status_code=404, detail="Embedding configuration not found")
    
    config.is_enabled = False
    db.commit()
    db.refresh(config)
    
    app_logger.log_api_request("PUT", f"/ai-config/embedding/{config_id}/disable", extra={"config_id": config_id})
    return config

@router.delete("/llm/{config_id}")
def delete_llm_config(config_id: int, db: Session = Depends(get_db)):
    """Delete an LLM configuration"""
    config = db.query(TenantLLMConfig).filter(TenantLLMConfig.id == config_id).first()
    if not config:
        raise HTTPException(status_code=404, detail="LLM configuration not found")
    
    db.delete(config)
    db.commit()
    
    app_logger.log_api_request("DELETE", f"/ai-config/llm/{config_id}", extra={"config_id": config_id})
    return {"message": "LLM configuration deleted successfully"}

@router.delete("/embedding/{config_id}")
def delete_embedding_config(config_id: int, db: Session = Depends(get_db)):
    """Delete an embedding configuration"""
    config = db.query(TenantEmbeddingConfig).filter(TenantEmbeddingConfig.id == config_id).first()
    if not config:
        raise HTTPException(status_code=404, detail="Embedding configuration not found")
    
    db.delete(config)
    db.commit()
    
    app_logger.log_api_request("DELETE", f"/ai-config/embedding/{config_id}", extra={"config_id": config_id})
    return {"message": "Embedding configuration deleted successfully"}

@router.get("/tenant/{tenant_id}/prompts", response_model=List[PromptResponse])
def get_tenant_prompts(tenant_id: int, db: Session = Depends(get_db)):
    """Get all prompts for a tenant"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    prompts = db.query(TenantPrompt).filter(TenantPrompt.tenant_id == tenant_id).all()
    return prompts

@router.post("/tenant/{tenant_id}/prompts", response_model=PromptResponse)
def create_tenant_prompt(tenant_id: int, prompt: PromptCreate, db: Session = Depends(get_db)):
    """Create a new prompt for a tenant"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    # Check if prompt already exists for this tenant
    existing_prompt = db.query(TenantPrompt).filter(TenantPrompt.tenant_id == tenant_id).first()
    if existing_prompt:
        raise HTTPException(status_code=400, detail="Prompt already exists for this tenant")
    
    new_prompt = TenantPrompt(
        tenant_id=tenant_id,
        system_prompt=prompt.system_prompt
    )
    
    db.add(new_prompt)
    db.commit()
    db.refresh(new_prompt)
    
    app_logger.log_api_request("POST", f"/ai-config/tenant/{tenant_id}/prompts", extra={"prompt_id": new_prompt.id, "tenant_id": tenant_id})
    return new_prompt

@router.put("/tenant/{tenant_id}/prompts", response_model=PromptResponse)
def update_tenant_prompt(tenant_id: int, prompt_update: PromptUpdate, db: Session = Depends(get_db)):
    """Update a tenant's prompt"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    existing_prompt = db.query(TenantPrompt).filter(TenantPrompt.tenant_id == tenant_id).first()
    if not existing_prompt:
        raise HTTPException(status_code=404, detail="Prompt not found for this tenant")
    
    # Update fields
    for field, value in prompt_update.dict(exclude_unset=True).items():
        setattr(existing_prompt, field, value)
    
    db.commit()
    db.refresh(existing_prompt)
    
    app_logger.log_api_request("PUT", f"/ai-config/tenant/{tenant_id}/prompts", extra={"prompt_id": existing_prompt.id, "tenant_id": tenant_id})
    return existing_prompt

@router.delete("/tenant/{tenant_id}/prompts")
def delete_tenant_prompt(tenant_id: int, db: Session = Depends(get_db)):
    """Delete a tenant's prompt"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    existing_prompt = db.query(TenantPrompt).filter(TenantPrompt.tenant_id == tenant_id).first()
    if not existing_prompt:
        raise HTTPException(status_code=404, detail="Prompt not found for this tenant")
    
    db.delete(existing_prompt)
    db.commit()
    
    app_logger.log_api_request("DELETE", f"/ai-config/tenant/{tenant_id}/prompts", extra={"tenant_id": tenant_id})
    return {"message": "Prompt deleted successfully"}

