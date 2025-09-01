from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from core.database import Base

class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    patient_whatsapp_number = Column(String, ForeignKey("patients.whatsapp_number"))
    tenant_id = Column(Integer, ForeignKey("tenants.id"))
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    status = Column(String, default="active")  # active, completed, etc.
    assigned_agent_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # Current assignee ID (single integer)
    assignment_status = Column(String, default="unassigned")  # assigned, unassigned, viewing
    assigned_at = Column(DateTime(timezone=True), nullable=True)  # When assignment happened
    unread_count = Column(Integer, default=0)  # Count of unread messages from patient since assignment
    is_ai_enabled = Column(Boolean, default=True)  # New field for AI control
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    patient = relationship("Patient", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation")
    assigned_agent = relationship("User", back_populates="conversations")
    department = relationship("Department")
    attachments = relationship("Attachment", back_populates="conversation")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"))
    sender_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # Link to specific user
    sender_type = Column(String, nullable=True)  # agent, admin, patient, bot, system
    content = Column(Text)
    message_type = Column(String, default="text")  # text, image, document, etc.
    whatsapp_message_id = Column(String, unique=True, nullable=True)  # WhatsApp's unique message ID to prevent duplicates
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    conversation = relationship("Conversation", back_populates="messages")
    sender_user = relationship("User", foreign_keys=[sender_user_id])
