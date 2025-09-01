from .tenant import Tenant, Department
from .user import User
from .patient import Patient
from .conversation import Conversation, Message
from .knowledge_base import KnowledgeBase
from .permission import Role
from .ai_config import APIKey, Model, TenantLLMConfig, TenantEmbeddingConfig, TenantVectorDBConfig, TenantPrompt
from .attachment import Attachment
from .integration import Integration
from .email_otp import EmailOTP

__all__ = [
    "Tenant",
    "Department", 
    "User",
    "Patient",
    "Conversation",
    "Message",
    "KnowledgeBase",
    "Role",
    "APIKey",
    "Model",
    "TenantLLMConfig",
    "TenantEmbeddingConfig",
    "TenantVectorDBConfig",
    "TenantPrompt",
    "Attachment",
    "Integration",
    "EmailOTP"
]
