from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from models.tenant import Tenant
from core.database import get_db
from schemas.tenant import TenantCreate, TenantResponse, TenantSecretCodeResponse, RegenerateSecretCodeResponse
from services.auth_service import AuthService
from typing import List

router = APIRouter()
auth_service = AuthService()

@router.get("/", response_model=List[TenantResponse])
def get_tenants(skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    tenants = db.query(Tenant).offset(skip).limit(limit).all()
    return tenants

@router.post("/", response_model=TenantResponse)
def create_tenant(tenant: TenantCreate, db: Session = Depends(get_db)):
    db_tenant = db.query(Tenant).filter(Tenant.email == tenant.email).first()
    if db_tenant:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Generate unique tenant secret code
    tenant_secret_code = auth_service.generate_tenant_secret_code()
    
    # Ensure the generated code is unique
    while db.query(Tenant).filter(Tenant.tenant_secret_code == tenant_secret_code).first():
        tenant_secret_code = auth_service.generate_tenant_secret_code()
    
    new_tenant = Tenant(
        **tenant.dict(),
        tenant_secret_code=tenant_secret_code
    )
    db.add(new_tenant)
    db.commit()
    db.refresh(new_tenant)
    return new_tenant

@router.get("/{tenant_id}/secret-code", response_model=TenantSecretCodeResponse)
def get_tenant_secret_code(tenant_id: int, db: Session = Depends(get_db)):
    """Get the tenant's current secret code"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    return TenantSecretCodeResponse(tenant_secret_code=tenant.tenant_secret_code)

@router.post("/{tenant_id}/regenerate-secret-code", response_model=RegenerateSecretCodeResponse)
def regenerate_tenant_secret_code(tenant_id: int, db: Session = Depends(get_db)):
    """Regenerate the tenant's secret code"""
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    # Generate new unique secret code
    new_secret_code = auth_service.generate_tenant_secret_code()
    
    # Ensure the generated code is unique
    while db.query(Tenant).filter(Tenant.tenant_secret_code == new_secret_code).first():
        new_secret_code = auth_service.generate_tenant_secret_code()
    
    # Update tenant with new secret code
    tenant.tenant_secret_code = new_secret_code
    db.commit()
    db.refresh(tenant)
    
    return RegenerateSecretCodeResponse(
        message="Tenant secret code regenerated successfully",
        new_secret_code=new_secret_code
    )
