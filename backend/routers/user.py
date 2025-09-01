from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from models.user import User
from models.tenant import Department
from models.permission import Role
from schemas.user import (
    UserResponse, UserUpdate, UserCreateWithSecret, UserLogin, LoginResponse,
    UserProfileResponse, UserProfileUpdateRequest, PasswordChangeRequest, AdminUserUpdateRequest
)
from services.auth_service import AuthService
from services.user_service import UserService
from core.database import get_db
from fastapi.security import OAuth2PasswordRequestForm
from services.logging_service import app_logger

router = APIRouter()
auth_service = AuthService()

@router.post("/signup", response_model=UserResponse)
def signup(user: UserCreateWithSecret, db: Session = Depends(get_db)):
    """Create a new user/agent with tenant secret code authentication"""
    try:
        # Check if user already exists
        existing_user = db.query(User).filter(User.email == user.email).first()
        if existing_user:
            raise HTTPException(status_code=400, detail="User with this email already exists")
        
        # Validate tenant secret code
        tenant = auth_service.validate_tenant_secret_code(db, user.tenant_secret_code)
        if not tenant:
            raise HTTPException(status_code=400, detail="Invalid tenant secret code")
        
        # Validate role exists if provided
        if user.role_id:
            role = db.query(Role).filter(Role.id == user.role_id, Role.is_active == True).first()
            if not role:
                raise HTTPException(status_code=400, detail="Role not found")
            
            # Department is optional for all roles - users can be assigned to departments later
        
        # Validate department exists if provided (and not 0)
        if user.department_id and user.department_id != 0:
            department = db.query(Department).filter(Department.id == user.department_id).first()
            if not department:
                raise HTTPException(status_code=400, detail="Department not found")
        elif user.department_id == 0:
            # Set department_id to None if 0 is provided
            user.department_id = None
        
        hashed_password = auth_service.get_password_hash(user.password)
        db_user = User(
            email=user.email,
            password_hash=hashed_password,
            name=user.name,
            tenant_id=tenant.id,  # Use the validated tenant ID
            role_id=user.role_id,
            department_id=user.department_id
        )
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        
        return db_user
    except ValueError as e:
        # Handle validation errors from Pydantic
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        app_logger.log_error("signup_error", str(e), user_id=user.email)
        raise HTTPException(status_code=500, detail="Error creating user")

@router.get("/", response_model=List[UserResponse])
def get_users(tenant_id: int, skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    """Get all users for a tenant"""
    users = db.query(User).filter(
        User.tenant_id == tenant_id
    ).offset(skip).limit(limit).all()
    
    # Convert to response format, handling NULL values
    user_responses = []
    for user in users:
        role_name = None
        if user.role:
            role_name = user.role.name
        
        user_responses.append(UserResponse(
            id=user.id,
            email=user.email,
            name=user.name or "",  # Handle NULL name
            tenant_id=user.tenant_id,
            role_id=user.role_id,
            role_name=role_name,
            department_id=user.department_id,
            is_active=user.is_active,
            is_verified=user.is_verified,
            created_at=user.created_at,
            updated_at=user.updated_at
        ))
    
    return user_responses

# Enhanced User Management Endpoints

@router.get("/{user_id}", response_model=UserProfileResponse)
def get_user_profile(user_id: int, db: Session = Depends(get_db)):
    """Get comprehensive user profile with all relationships"""
    user_service = UserService(db)
    return user_service.get_comprehensive_user_profile(user_id)

@router.put("/{user_id}/profile", response_model=UserProfileResponse)
def update_user_profile(
    user_id: int, 
    profile_update: UserProfileUpdateRequest, 
    db: Session = Depends(get_db)
):
    """Update user's own basic profile (users can only modify their own profile)"""
    user_service = UserService(db)
    update_data = profile_update.dict(exclude_unset=True)
    return user_service.update_user_profile(user_id, update_data, user_id)  # Use user_id as requesting_user_id

@router.put("/{user_id}/password")
def change_user_password(
    user_id: int, 
    password_data: PasswordChangeRequest, 
    db: Session = Depends(get_db)
):
    """Change user password (requires tenant secret code)"""
    user_service = UserService(db)
    return user_service.change_user_password(user_id, password_data.dict(), 0)  # Pass 0 as tenant_id placeholder

@router.put("/{user_id}/admin", response_model=UserProfileResponse)
def admin_update_user(
    user_id: int, 
    admin_update: AdminUserUpdateRequest, 
    db: Session = Depends(get_db)
):
    """Admin update user (full control including password, role, department)"""
    user_service = UserService(db)
    update_data = admin_update.dict(exclude_unset=True)
    return user_service.admin_update_user(user_id, update_data, user_id)  # Use user_id as admin_user_id

@router.delete("/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    """Admin delete user (soft delete)"""
    user_service = UserService(db)
    return user_service.delete_user(user_id, user_id)  # Use user_id as admin_user_id

@router.post("/login", response_model=LoginResponse)
def login(login_data: UserLogin, db: Session = Depends(get_db)):
    """Login with tenant secret code authentication"""
    try:
        # Authenticate user with tenant secret code
        auth_result = auth_service.authenticate_user_with_tenant_code(
            db, login_data.email, login_data.password, login_data.tenant_secret_code
        )
        
        if not auth_result:
            raise HTTPException(status_code=400, detail="Invalid credentials or tenant secret code")
        
        user, tenant = auth_result
        
        # Get all tenant mappings for this user
        tenant_mappings = auth_service.get_user_tenant_mappings(db, user.id)
        
        # Create access token
        access_token = auth_service.create_access_token(data={"sub": user.email})
        
        # Prepare user response
        role_name = None
        if user.role:
            role_name = user.role.name
        
        user_response = UserResponse(
            id=user.id,
            email=user.email,
            name=user.name or "",
            tenant_id=user.tenant_id,
            role_id=user.role_id,
            role_name=role_name,
            department_id=user.department_id,
            is_active=user.is_active,
            is_verified=user.is_verified,
            created_at=user.created_at,
            updated_at=user.updated_at
        )
        
        return LoginResponse(
            access_token=access_token,
            token_type="bearer",
            user=user_response,
            tenant_mappings=tenant_mappings
        )
    
    except Exception as e:
        app_logger.log_error("login_error", str(e), user_id=login_data.email)
        raise HTTPException(status_code=500, detail="Error during login")
