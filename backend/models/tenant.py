from sqlalchemy import Column, Integer, String, ForeignKey, JSON, Boolean
from sqlalchemy.orm import relationship
from core.database import Base

class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)
    tenant_secret_code = Column(String, unique=True, index=True)  # New field for agent authentication
    max_team_member_allowed = Column(Integer)
    max_conversations_allowed = Column(Integer)
    max_outgoing_messages_per_day = Column(Integer)

    departments = relationship("Department", back_populates="tenant")
    llm_configs = relationship("TenantLLMConfig", back_populates="tenant")
    embedding_configs = relationship("TenantEmbeddingConfig", back_populates="tenant")
    api_keys = relationship("APIKey", back_populates="tenant")
    prompts = relationship("TenantPrompt", back_populates="tenant")
    vector_db_configs = relationship("TenantVectorDBConfig", back_populates="tenant")
    integrations = relationship("Integration", back_populates="tenant")

class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    department_number = Column(String, unique=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"))

    tenant = relationship("Tenant", back_populates="departments")
    integrations = relationship("Integration", back_populates="department")
