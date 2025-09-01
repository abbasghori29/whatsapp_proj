from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import and_
from models.user import User
from models.tenant import Tenant, Department
from models.permission import Role
from services.auth_service import AuthService
from services.encryption_service import EncryptionService
from fastapi import HTTPException, status
from datetime import datetime
import re

class UserService:
    def __init__(self, db: Session):
        self.db = db
        self.auth_service = AuthService()
        self.encryption_service = EncryptionService()
    
    def get_comprehensive_user_profile(self, user_id: int) -> Dict[str, Any]:
        """Get comprehensive user profile with all relationships"""
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Get tenant details
        tenant = self.db.query(Tenant).filter(Tenant.id == user.tenant_id).first()
        tenant_info = {
            "id": tenant.id,
            "name": tenant.name,
            "email": tenant.email
        } if tenant else {}
        
        # Get department details
        department_info = None
        if user.department_id:
            department = self.db.query(Department).filter(Department.id == user.department_id).first()
            if department:
                department_info = {
                    "id": department.id,
                    "name": department.name,
                    "tenant_id": department.tenant_id
                }
        
        # Get role details
        role_info = None
        if user.role_id:
            role = self.db.query(Role).filter(Role.id == user.role_id).first()
            if role:
                role_info = {
                    "id": role.id,
                    "name": role.name,
                    "permissions": role.permissions or []
                }
        
        # Build comprehensive response
        profile = {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "tenant_id": user.tenant_id,
            "role_id": user.role_id,
            "role_name": role_info["name"] if role_info else None,
            "department_id": user.department_id,
            "department_name": department_info["name"] if department_info else None,
            "is_active": user.is_active,
            "is_verified": user.is_verified,
            "created_at": user.created_at,
            "updated_at": user.updated_at,
            "tenant": tenant_info,
            "department": department_info,
            "role": role_info
        }
        
        return profile
    
    def update_user_profile(self, user_id: int, update_data: Dict[str, Any], requesting_user_id: int) -> Dict[str, Any]:
        """Update user profile - users can only update their own basic profile"""
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Users can only update their own profile
        if user_id != requesting_user_id:
            raise HTTPException(status_code=403, detail="You can only update your own profile")
        
        # Only allow basic profile fields
        allowed_fields = {"name", "email"}
        filtered_data = {k: v for k, v in update_data.items() if k in allowed_fields}
        
        if not filtered_data:
            raise HTTPException(status_code=400, detail="No valid fields to update")
        
        # Validate email if being updated
        if "email" in filtered_data:
            if filtered_data["email"] != user.email:
                # Check if email already exists
                existing_user = self.db.query(User).filter(
                    and_(User.email == filtered_data["email"], User.id != user_id)
                ).first()
                if existing_user:
                    raise HTTPException(status_code=400, detail="Email already exists")
        
        # Update fields
        for field, value in filtered_data.items():
            setattr(user, field, value)
        
        user.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(user)
        
        return self.get_comprehensive_user_profile(user_id)
    
    def change_user_password(self, user_id: int, password_data: Dict[str, Any], tenant_id: int) -> Dict[str, str]:
        """Change user password requiring tenant secret code and old password"""
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Validate user belongs to the tenant
        if user.tenant_id != tenant_id:
            raise HTTPException(status_code=403, detail="User not found in this tenant")
        
        # Validate tenant secret code
        tenant = self.db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant or tenant.tenant_secret_code != password_data["tenant_secret_code"]:
            raise HTTPException(status_code=400, detail="Invalid tenant secret code")
        
        # Validate old password
        if not self.auth_service.verify_password(password_data["old_password"], user.password_hash):
            raise HTTPException(status_code=400, detail="Invalid old password")
        
        # Validate new password
        if password_data["new_password"] != password_data["confirm_password"]:
            raise HTTPException(status_code=400, detail="New passwords do not match")
        
        # Validate password strength
        password_validation = self._validate_password_strength(password_data["new_password"])
        if not password_validation["is_valid"]:
            raise HTTPException(status_code=400, detail=password_validation["message"])
        
        # Update password
        new_password_hash = self.auth_service.get_password_hash(password_data["new_password"])
        user.password_hash = new_password_hash
        user.updated_at = datetime.utcnow()
        
        self.db.commit()
        
        return {"message": "Password changed successfully"}
    
    def admin_update_user(self, user_id: int, update_data: Dict[str, Any], admin_user_id: int) -> Dict[str, Any]:
        """Admin update user with full control"""
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Validate admin permissions
        admin_user = self.db.query(User).filter(User.id == admin_user_id).first()
        if not admin_user or not admin_user.is_active:
            raise HTTPException(status_code=403, detail="Admin user not found or inactive")
        
        # Check if admin user has admin role
        if admin_user.role_id:
            admin_role = self.db.query(Role).filter(Role.id == admin_user.role_id).first()
            if not admin_role or admin_role.name != "admin":
                raise HTTPException(status_code=403, detail="Insufficient permissions")
        
        # Validate role exists if being updated
        if "role_id" in update_data and update_data["role_id"]:
            role = self.db.query(Role).filter(Role.id == update_data["role_id"]).first()
            if not role:
                raise HTTPException(status_code=400, detail="Role not found")
        
        # Validate department exists if being updated
        if "department_id" in update_data and update_data["department_id"]:
            department = self.db.query(Department).filter(Department.id == update_data["department_id"]).first()
            if not department:
                raise HTTPException(status_code=400, detail="Department not found")
        
        # Validate email if being updated
        if "email" in update_data and update_data["email"] != user.email:
            existing_user = self.db.query(User).filter(
                and_(User.email == update_data["email"], User.id != user_id)
            ).first()
            if existing_user:
                raise HTTPException(status_code=400, detail="Email already exists")
        
        # Handle password update if provided
        if "password" in update_data and update_data["password"]:
            password_validation = self._validate_password_strength(update_data["password"])
            if not password_validation["is_valid"]:
                raise HTTPException(status_code=400, detail=password_validation["message"])
            
            # Hash the new password
            update_data["password_hash"] = self.auth_service.get_password_hash(update_data["password"])
            del update_data["password"]  # Remove plain text password
        
        # Update fields
        for field, value in update_data.items():
            if hasattr(user, field):
                setattr(user, field, value)
        
        user.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(user)
        
        return self.get_comprehensive_user_profile(user_id)
    
    def delete_user(self, user_id: int, admin_user_id: int) -> Dict[str, str]:
        """Delete user (soft delete) - admin only"""
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Validate admin permissions
        admin_user = self.db.query(User).filter(User.id == admin_user_id).first()
        if not admin_user or not admin_user.is_active:
            raise HTTPException(status_code=403, detail="Admin user not found or inactive")
        
        # Check if admin user has admin role
        if admin_user.role_id:
            admin_role = self.db.query(Role).filter(Role.id == admin_user.role_id).first()
            if not admin_role or admin_role.name != "admin":
                raise HTTPException(status_code=403, detail="Insufficient permissions")
        
        # Soft delete
        user.is_active = False
        user.updated_at = datetime.utcnow()
        self.db.commit()
        
        return {"message": "User deleted successfully"}
    
    def _validate_password_strength(self, password: str) -> Dict[str, Any]:
        """Validate password strength"""
        if len(password) < 8:
            return {"is_valid": False, "message": "Password must be at least 8 characters long"}
        
        if not re.search(r"[A-Z]", password):
            return {"is_valid": False, "message": "Password must contain at least one uppercase letter"}
        
        if not re.search(r"[a-z]", password):
            return {"is_valid": False, "message": "Password must contain at least one lowercase letter"}
        
        if not re.search(r"\d", password):
            return {"is_valid": False, "message": "Password must contain at least one number"}
        
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            return {"is_valid": False, "message": "Password must contain at least one special character"}
        
        return {"is_valid": True, "message": "Password meets strength requirements"} 