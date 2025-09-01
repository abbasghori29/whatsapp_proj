from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class PineconeConfigCreate(BaseModel):
    tenant_id: int = Field(..., description="Tenant ID")
    api_key: str = Field(..., description="Pinecone API key")

class PineconeConfigUpdate(BaseModel):
    api_key: str = Field(..., description="Pinecone API key")

class PineconeConfigResponse(BaseModel):
    id: int
    tenant_id: int
    api_key: str
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class PineconeConfigValidationRequest(BaseModel):
    api_key: str = Field(..., description="Pinecone API key to validate")

class PineconeConfigValidationResponse(BaseModel):
    is_valid: bool
    message: str

class PineconeConfigStatusResponse(BaseModel):
    has_config: bool
    tenant_id: int 