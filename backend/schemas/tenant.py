from pydantic import BaseModel, EmailStr
from typing import Optional, Dict, Any, List

class TenantBase(BaseModel):
    name: str
    email: EmailStr
    max_team_member_allowed: int = 5
    max_conversations_allowed: int = 30
    max_outgoing_messages_per_day: int = 800

class TenantCreate(TenantBase):
    pass

class TenantResponse(TenantBase):
    id: int
    tenant_secret_code: str
    
    class Config:
        from_attributes = True

class TenantSecretCodeResponse(BaseModel):
    tenant_secret_code: str
    
class RegenerateSecretCodeResponse(BaseModel):
    message: str
    new_secret_code: str

class DepartmentBase(BaseModel):
    name: str
    department_number: str
    tenant_id: int

class DepartmentCreate(DepartmentBase):
    pass

class DepartmentResponse(DepartmentBase):
    id: int
    
    class Config:
        from_attributes = True
