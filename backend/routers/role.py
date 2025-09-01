from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from models.permission import Role
from schemas.role import RoleCreate, RoleUpdate, RoleResponse
from core.database import get_db
from services.logging_service import app_logger
from services.role_seeding_service import RoleSeedingService
from models.user import User

router = APIRouter()

@router.get("/", response_model=List[RoleResponse])
def get_roles(db: Session = Depends(get_db)):
    """Get all roles"""
    roles = db.query(Role).filter(Role.is_active == True).all()
    return roles

@router.get("/{role_id}", response_model=RoleResponse)
def get_role(role_id: int, db: Session = Depends(get_db)):
    """Get a specific role"""
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    return role

@router.post("/", response_model=RoleResponse)
def create_role(role: RoleCreate, db: Session = Depends(get_db)):
    """Create a new role"""
    # Check if role name already exists
    existing_role = db.query(Role).filter(Role.name == role.name).first()
    if existing_role:
        raise HTTPException(status_code=400, detail="Role name already exists")
    
    # No permission validation needed - accept any string permissions
    new_role = Role(**role.dict())
    db.add(new_role)
    db.commit()
    db.refresh(new_role)
    
    app_logger.log_api_request("POST", "/role/create", extra={"role_id": new_role.id})
    return new_role

@router.post("/seed", tags=["Role Seeding"])
def seed_roles(db: Session = Depends(get_db)):
    """Manually trigger role seeding (creates/updates predefined roles)"""
    try:
        success = RoleSeedingService.seed_roles(db)
        if success:
            app_logger.log_api_request("POST", "/role/seed", extra={"status": "success"})
            return {"message": "Role seeding completed successfully", "status": "success"}
        else:
            app_logger.log_api_request("POST", "/role/seed", extra={"status": "failed"})
            raise HTTPException(status_code=500, detail="Role seeding failed")
    except Exception as e:
        app_logger.log_error("role_seeding_error", f"Manual role seeding failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Role seeding error: {str(e)}")

@router.put("/{role_id}", response_model=RoleResponse)
def update_role(role_id: int, role_update: RoleUpdate, db: Session = Depends(get_db)):
    """Update an existing role"""
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    
    # Update fields
    update_data = role_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(role, field, value)
    
    db.commit()
    db.refresh(role)
    
    app_logger.log_api_request("PUT", f"/role/{role_id}", extra={"role_id": role_id})
    return role

@router.delete("/{role_id}")
def delete_role(role_id: int, db: Session = Depends(get_db)):
    """Delete a role (soft delete)"""
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    
    # Check if role is assigned to any users
    users_with_role = db.query(User).filter(User.role_id == role_id).count()
    if users_with_role > 0:
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot delete role. It is assigned to {users_with_role} user(s)"
        )
    
    role.is_active = False
    db.commit()
    
    app_logger.log_api_request("DELETE", f"/role/{role_id}", extra={"role_id": role_id})
    return {"message": "Role deleted successfully"}

 