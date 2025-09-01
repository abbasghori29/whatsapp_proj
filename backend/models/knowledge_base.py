from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text, BigInteger, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from core.database import Base

class KnowledgeBase(Base):
    __tablename__ = "knowledge_base"
    
    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"))
    document_name = Column(String, nullable=False)  # Display name for the document
    original_filename = Column(String, nullable=False)  # Original file name when uploaded
    document_type = Column(String, nullable=False)  # pdf, docx, csv
    file_size = Column(BigInteger)  # File size in bytes
    content_length = Column(Integer)  # Length of extracted content
    vector_ids = Column(JSON)  # List of Pinecone vector IDs (one per chunk)
    chunk_count = Column(Integer, default=0)  # Number of chunks created
    is_enabled = Column(Boolean, default=True)
    embedding_model_id = Column(Integer, ForeignKey("models.id"), nullable=False)  # Link to the embedding model used
    embedding_provider_name = Column(String, nullable=False)  # For easier querying
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    tenant = relationship("Tenant")
    embedding_model = relationship("Model")
    # Removed problematic relationship - will get embedding_config_id via query instead
