from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from models.user import User
from models.permission import Role
from schemas.permission import (
    PermissionCategoryResponse, UserPermissionsResponse
)
from core.database import get_db
from services.logging_service import app_logger

router = APIRouter()

# Define permission categories for frontend display
PERMISSION_CATEGORIES = {
    "conversation": [
        "conversation.read",
        "conversation.create", 
        "conversation.update",
        "conversation.delete",
        "conversation.assign",
        "conversation.close"
    ],
    "message": [
        "message.read",
        "message.send",
        "message.delete"
    ],
    "user": [
        "user.read",
        "user.create",
        "user.update", 
        "user.delete"
    ],
    "team": [
        "team.read",
        "team.create",
        "team.update",
        "team.delete"
    ],
    "ai": [
        "ai.config.read",
        "ai.config.update",
        "ai.knowledge_base.read",
        "ai.knowledge_base.update"
    ],
    "reports": [
        "reports.read",
        "reports.export"
    ],
    "settings": [
        "settings.read",
        "settings.update"
    ],
    "department": [
        "department.read",
        "department.create",
        "department.update",
        "department.delete"
    ]
}

@router.get("/categories", response_model=PermissionCategoryResponse)
def get_permission_categories(db: Session = Depends(get_db)):
    """Get all roles from roles table"""
    roles = db.query(Role).filter(Role.is_active == True).all()
    
    roles_data = []
    for role in roles:
        roles_data.append({
            "id": role.id,
            "name": role.name,
            "description": role.description,
            "permissions": role.permissions or [],
            "is_active": role.is_active,
            "created_at": role.created_at,
            "updated_at": role.updated_at
        })
    
    return PermissionCategoryResponse(roles=roles_data)

@router.get("/user/{user_id}/permissions", response_model=UserPermissionsResponse)
def get_user_permissions(user_id: int, db: Session = Depends(get_db)):
    """Get all permissions for a specific user with full role object"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Get full role object
    user_role = None
    role_permissions = []
    if user.role_id:
        role = db.query(Role).filter(Role.id == user.role_id, Role.is_active == True).first()
        if role:
            user_role = {
                "id": role.id,
                "name": role.name,
                "description": role.description,
                "permissions": role.permissions or [],
                "is_active": role.is_active,
                "created_at": role.created_at,
                "updated_at": role.updated_at
            }
            role_permissions = role.permissions or []
    
    # Get custom permissions
    custom_permissions = user.custom_permissions or []
    
    # Combine all permissions
    all_permissions = list(set(role_permissions + custom_permissions))
    
    return UserPermissionsResponse(
        user_id=user_id,
        user_role=user_role,
        permissions=all_permissions,
        custom_permissions=custom_permissions
    )



 