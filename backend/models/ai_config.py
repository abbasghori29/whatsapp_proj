from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, JSON, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from core.database import Base

class APIKey(Base):
    __tablename__ = "api_keys"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"))
    model_id = Column(Integer, ForeignKey("models.id"))  # Direct reference to model
    api_key = Column(String)            # Encrypted API key
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    tenant = relationship("Tenant", back_populates="api_keys")
    model = relationship("Model")  # Direct relationship to model

class Model(Base):
    __tablename__ = "models"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True)  # "gpt-4", "gpt-4o", "gemini-pro"
    provider_name = Column(String)      # "OpenAI", "Google"
    model_type = Column(String)         # "llm", "embedding"
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class TenantLLMConfig(Base):
    __tablename__ = "tenant_llm_configs"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"))
    model_id = Column(Integer, ForeignKey("models.id"))
    is_enabled = Column(Boolean, default=False)
    temperature = Column(Numeric(3, 2), default=0.7)  # Decimal with 2 decimal places, range 0.00-1.00
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    tenant = relationship("Tenant", back_populates="llm_configs")
    model = relationship("Model")

class TenantEmbeddingConfig(Base):
    __tablename__ = "tenant_embedding_configs"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"))
    model_id = Column(Integer, ForeignKey("models.id"))
    is_enabled = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    tenant = relationship("Tenant", back_populates="embedding_configs")
    model = relationship("Model") 

class TenantVectorDBConfig(Base):
    __tablename__ = "tenant_vector_db_configs"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), unique=True)  # One config per tenant
    pinecone_api_key = Column(String, nullable=True)  # Encrypted Pinecone API key
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    tenant = relationship("Tenant", back_populates="vector_db_configs")

class TenantPrompt(Base):
    __tablename__ = "tenant_prompts"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), unique=True)  # Unique constraint - one prompt per tenant
    system_prompt = Column(String, nullable=False)  # The actual prompt text
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    tenant = relationship("Tenant", back_populates="prompts") 