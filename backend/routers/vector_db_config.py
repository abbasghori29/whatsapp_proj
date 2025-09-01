from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from core.database import get_db
from services.vector_db_config_service import VectorDBConfigService
from schemas.vector_db_config import (
    PineconeConfigCreate,
    PineconeConfigUpdate,
    PineconeConfigResponse,
    PineconeConfigValidationRequest,
    PineconeConfigValidationResponse,
    PineconeConfigStatusResponse
)

router = APIRouter(prefix="/pinecone-config")

@router.post("/", response_model=PineconeConfigResponse)
def create_pinecone_config(
    config_data: PineconeConfigCreate,
    db: Session = Depends(get_db)
):
    """Create a new Pinecone configuration for a tenant"""
    service = VectorDBConfigService(db)
    return service.create_tenant_pinecone_config(
        tenant_id=config_data.tenant_id,
        api_key=config_data.api_key
    )

@router.get("/{tenant_id}", response_model=PineconeConfigResponse)
def get_pinecone_config(tenant_id: int, db: Session = Depends(get_db)):
    """Get Pinecone configuration for a tenant"""
    service = VectorDBConfigService(db)
    config = service.get_tenant_pinecone_config(tenant_id)
    
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pinecone configuration not found"
        )
    
    return config

@router.put("/{tenant_id}", response_model=PineconeConfigResponse)
def update_pinecone_config(
    tenant_id: int,
    config_data: PineconeConfigUpdate,
    db: Session = Depends(get_db)
):
    """Update Pinecone configuration for a tenant"""
    service = VectorDBConfigService(db)
    return service.update_tenant_pinecone_config(
        tenant_id=tenant_id,
        api_key=config_data.api_key
    )

@router.delete("/{tenant_id}")
def delete_pinecone_config(tenant_id: int, db: Session = Depends(get_db)):
    """Delete Pinecone configuration for a tenant"""
    service = VectorDBConfigService(db)
    service.delete_tenant_pinecone_config(tenant_id)
    return {"message": "Pinecone configuration deleted successfully"}

@router.post("/validate", response_model=PineconeConfigValidationResponse)
def validate_api_key(
    validation_data: PineconeConfigValidationRequest,
    db: Session = Depends(get_db)
):
    """Validate a Pinecone API key"""
    service = VectorDBConfigService(db)
    is_valid, message = service.validate_pinecone_api_key(validation_data.api_key)
    
    return PineconeConfigValidationResponse(
        is_valid=is_valid,
        message=message
    )

@router.get("/{tenant_id}/status", response_model=PineconeConfigStatusResponse)
def get_pinecone_status(tenant_id: int, db: Session = Depends(get_db)):
    """Get Pinecone configuration status for a tenant"""
    service = VectorDBConfigService(db)
    has_config = service.has_tenant_pinecone_config(tenant_id)
    
    return PineconeConfigStatusResponse(
        has_config=has_config,
        tenant_id=tenant_id
    ) 