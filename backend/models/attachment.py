from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, BigInteger
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from core.database import Base


class Attachment(Base):
    """Model for file attachments"""
    __tablename__ = "attachments"
    
    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"))
    original_filename = Column(String, nullable=False)
    stored_filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_type = Column(String, nullable=False)  # MIME type
    file_size = Column(BigInteger, nullable=False)  # File size in bytes
    download_url = Column(String, nullable=True)  # Original WhatsApp URL
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)  # 30-day retention
    
    conversation = relationship("Conversation", back_populates="attachments") 