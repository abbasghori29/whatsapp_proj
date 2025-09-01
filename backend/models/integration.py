from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, JSON, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from core.database import Base


class Integration(Base):
    """Model for platform integrations (WhatsApp, Instagram, Telegram, etc.)"""
    __tablename__ = "integrations"
    
    id = Column(Integer, primary_key=True, index=True)
    platform = Column(String, nullable=False, index=True)  # whatsapp, instagram, telegram, etc.
    tenant_id = Column(Integer, ForeignKey("tenants.id"))
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)  # Only for WhatsApp
    config = Column(JSON)  # Flexible platform-specific configuration
    is_active = Column(Boolean, default=True)
    start_date = Column(DateTime(timezone=True), nullable=True)  # Integration start date
    end_date = Column(DateTime(timezone=True), nullable=True)  # Integration end date
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    tenant = relationship("Tenant", back_populates="integrations")
    department = relationship("Department", back_populates="integrations")


 