from pydantic import BaseModel, EmailStr, validator
from typing import Optional, List, Dict, Any
from datetime import datetime

class UserBase(BaseModel):
    email: EmailStr
    name: str
    tenant_id: int
    role_id: Optional[int] = None
    department_id: Optional[int] = None

class UserCreate(UserBase):
    password: str

    @validator('department_id')
    def validate_department_for_role(cls, v, values):
        # Department is optional for all roles - users can be assigned to departments later
        return v

class UserCreateWithSecret(BaseModel):
    """User creation schema that includes tenant_secret_code"""
    email: EmailStr
    password: str
    name: str
    tenant_secret_code: str
    role_id: Optional[int] = None
    department_id: Optional[int] = None

class UserLogin(BaseModel):
    """Login schema that includes tenant_secret_code"""
    email: EmailStr
    password: str
    tenant_secret_code: str

class UserUpdate(BaseModel):
    name: Optional[str] = None
    role_id: Optional[int] = None
    department_id: Optional[int] = None
    is_active: Optional[bool] = None

# Enhanced schemas for comprehensive user management
class UserProfileResponse(BaseModel):
    """Comprehensive user profile response with all relationships"""
    id: int
    email: str
    name: Optional[str] = None
    tenant_id: int
    role_id: Optional[int] = None
    role_name: Optional[str] = None
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    # Relationship details
    tenant: Dict[str, Any] = {}  # Basic tenant info
    department: Optional[Dict[str, Any]] = None  # Basic department info
    role: Optional[Dict[str, Any]] = None  # Basic role info
    
    class Config:
        from_attributes = True

class UserProfileUpdateRequest(BaseModel):
    """Basic profile fields that users can modify themselves"""
    name: Optional[str] = None
    email: Optional[str] = None

class PasswordChangeRequest(BaseModel):
    """Password change request requiring tenant secret code"""
    tenant_secret_code: str
    old_password: str
    new_password: str
    confirm_password: str

class AdminUserUpdateRequest(BaseModel):
    """Admin-only user update with full control"""
    name: Optional[str] = None
    email: Optional[str] = None
    department_id: Optional[int] = None
    role_id: Optional[int] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None  # Admin can set new password directly

class UserResponse(BaseModel):
    id: int
    email: str
    name: Optional[str] = None
    tenant_id: int
    role_id: Optional[int] = None
    role_name: Optional[str] = None  # For display purposes
    department_id: Optional[int] = None
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class LoginResponse(BaseModel):
    """Login response with user info and token"""
    access_token: str
    token_type: str
    user: UserResponse
    tenant_mappings: List[int]  # List of tenant IDs this user has access to
