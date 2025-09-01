from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime

class ModelBase(BaseModel):
    name: str
    provider_name: str
    model_type: str

class ModelCreate(ModelBase):
    pass

class ModelResponse(ModelBase):
    id: int
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class APIKeyBase(BaseModel):
    model_id: int
    api_key: str

class APIKeyCreate(APIKeyBase):
    tenant_id: int

class APIKeyUpdate(BaseModel):
    api_key: Optional[str] = None
    is_active: Optional[bool] = None

class APIKeyResponse(APIKeyBase):
    id: int
    tenant_id: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    model: ModelResponse
    
    class Config:
        from_attributes = True

class LLMConfigBase(BaseModel):
    model_id: int
    temperature: float = 0.7

class LLMConfigCreate(LLMConfigBase):
    tenant_id: int

class LLMConfigResponse(BaseModel):
    id: int
    tenant_id: int
    model_id: int
    is_enabled: bool
    temperature: float
    created_at: datetime
    updated_at: Optional[datetime] = None
    model: ModelResponse
    
    class Config:
        from_attributes = True

class EmbeddingConfigBase(BaseModel):
    model_id: int

class EmbeddingConfigCreate(EmbeddingConfigBase):
    tenant_id: int

class EmbeddingConfigResponse(BaseModel):
    id: int
    tenant_id: int
    model_id: int
    is_enabled: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    model: ModelResponse
    
    class Config:
        from_attributes = True

class ProviderWithModels(BaseModel):
    provider_name: str
    models: List[ModelResponse]

class BotResponseRequest(BaseModel):
    tenant_id: int
    question: str

class BotResponseResponse(BaseModel):
    tenant_id: int
    question: str
    response: str
    model_used: Dict[str, Any]
    prompt_used: Dict[str, Any]
    knowledge_base_used: bool
    context_sources: List[Dict[str, Any]]
    embedding_available: bool
    timestamp: str

class PromptBase(BaseModel):
    system_prompt: str

class PromptCreate(PromptBase):
    tenant_id: int

class PromptUpdate(BaseModel):
    tenant_id: int
    system_prompt: Optional[str] = None



class PromptResponse(PromptBase):
    id: int
    tenant_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True 