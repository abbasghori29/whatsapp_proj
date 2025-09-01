from pydantic import BaseModel
from typing import List, Optional, Dict
from datetime import datetime

class KnowledgeBaseBase(BaseModel):
    document_name: str
    original_filename: str
    document_type: str
    is_enabled: bool = True

class KnowledgeBaseCreate(KnowledgeBaseBase):
    tenant_id: int
    embedding_model_id: int

class KnowledgeBaseUpdate(BaseModel):
    document_name: Optional[str] = None
    is_enabled: Optional[bool] = None

class KnowledgeBaseResponse(KnowledgeBaseBase):
    id: int
    tenant_id: int
    file_size: int
    content_length: int
    chunk_count: int
    vector_ids: List[str]
    embedding_model_id: int
    embedding_config_id: Optional[int] = None  # Add embedding config ID
    embedding_provider_name: str
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True

class FileUploadResponse(BaseModel):
    id: int
    message: str
    document_name: str
    chunk_count: int
    embedding_provider_name: str
    embedding_config_id: int  # Add embedding config ID

class KnowledgeBaseListResponse(BaseModel):
    documents: List[KnowledgeBaseResponse]
    total: int
    page: int
    page_size: int

class KnowledgeBaseProviderStats(BaseModel):
    provider_id: int
    provider_name: str
    document_count: int
    total_chunks: int
    enabled_documents: int

class KnowledgeBaseStats(BaseModel):
    total_documents: int
    total_chunks: int
    providers: List[KnowledgeBaseProviderStats]
    enabled_documents: int 