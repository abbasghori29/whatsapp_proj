from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from core.database import get_db
from models.integration import Integration
from schemas.platform_config import PlatformConfigRequest, PlatformConfigResponse, PlatformListResponse
from services.platform_factory import PlatformConfigManager

router = APIRouter(tags=["Platform Configuration"])


@router.post("/platform-config", response_model=PlatformConfigResponse)
async def configure_platform(
    request: PlatformConfigRequest,
    db: Session = Depends(get_db)
):
    """
    Configure a platform with flexible parameters
    
    This endpoint allows you to configure any messaging platform with any configuration parameters.
    The system stores all parameters as-is, making it future-proof for API changes.
    """
    try:
        # Validate platform
        supported_platforms = PlatformConfigManager.get_supported_platforms()
        if request.platform not in supported_platforms:
            raise HTTPException(
                status_code=400, 
                detail=f"Unsupported platform: {request.platform}. Supported platforms: {supported_platforms}"
            )
        
        # Validate required fields
        validation = PlatformConfigManager.validate_config(request.platform, request.config)
        if not validation["valid"]:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required configuration fields for {request.platform}: {validation['missing_keys']}"
            )
        
        # Check if integration already exists
        existing_integration = db.query(Integration).filter(
            Integration.platform == request.platform,
            Integration.tenant_id == request.tenant_id,
            Integration.department_id == request.department_id,
            Integration.is_active == True
        ).first()
        
        if existing_integration:
            # Update existing integration
            existing_integration.config = request.config
            existing_integration.is_active = request.is_active
            if request.start_date:
                existing_integration.start_date = datetime.fromisoformat(request.start_date.replace('Z', '+00:00'))
            if request.end_date:
                existing_integration.end_date = datetime.fromisoformat(request.end_date.replace('Z', '+00:00'))
            existing_integration.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(existing_integration)
            
            return PlatformConfigResponse(
                id=existing_integration.id,
                platform=existing_integration.platform,
                tenant_id=existing_integration.tenant_id,
                department_id=existing_integration.department_id,
                is_active=existing_integration.is_active,
                start_date=existing_integration.start_date.isoformat() if existing_integration.start_date else None,
                end_date=existing_integration.end_date.isoformat() if existing_integration.end_date else None,
                config=existing_integration.config or {},
                created_at=existing_integration.created_at.isoformat() if existing_integration.created_at else None,
                updated_at=existing_integration.updated_at.isoformat() if existing_integration.updated_at else None
            )
        else:
            # Create new integration
            integration = Integration(
                platform=request.platform,
                tenant_id=request.tenant_id,
                department_id=request.department_id,
                config=request.config,
                is_active=request.is_active
            )
            
            # Set start and end dates if provided
            if request.start_date:
                integration.start_date = datetime.fromisoformat(request.start_date.replace('Z', '+00:00'))
            if request.end_date:
                integration.end_date = datetime.fromisoformat(request.end_date.replace('Z', '+00:00'))
            
            db.add(integration)
            db.commit()
            db.refresh(integration)
            
            return PlatformConfigResponse(
                id=integration.id,
                platform=integration.platform,
                tenant_id=integration.tenant_id,
                department_id=integration.department_id,
                is_active=integration.is_active,
                start_date=integration.start_date.isoformat() if integration.start_date else None,
                end_date=integration.end_date.isoformat() if integration.end_date else None,
                config=integration.config or {},
                created_at=integration.created_at.isoformat() if integration.created_at else None,
                updated_at=integration.updated_at.isoformat() if integration.updated_at else None
            )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error configuring platform: {str(e)}")


@router.get("/platform-config/{platform}", response_model=PlatformConfigResponse)
async def get_platform_config(
    platform: str,
    tenant_id: int,
    department_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get platform configuration"""
    try:
        query = db.query(Integration).filter(
            Integration.platform == platform,
            Integration.tenant_id == tenant_id,
            Integration.is_active == True
        )
        
        if department_id:
            query = query.filter(Integration.department_id == department_id)
        
        integration = query.first()
        
        if not integration:
            raise HTTPException(
                status_code=404,
                detail=f"No active {platform} configuration found for tenant {tenant_id}"
            )
        
        return PlatformConfigResponse(
            id=integration.id,
            platform=integration.platform,
            tenant_id=integration.tenant_id,
            department_id=integration.department_id,
            is_active=integration.is_active,
            start_date=integration.start_date.isoformat() if integration.start_date else None,
            end_date=integration.end_date.isoformat() if integration.end_date else None,
            config=integration.config or {},
            created_at=integration.created_at.isoformat() if integration.created_at else None,
            updated_at=integration.updated_at.isoformat() if integration.updated_at else None
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting platform config: {str(e)}")


@router.put("/platform-config", response_model=PlatformConfigResponse)
async def update_platform_config(
    request: PlatformConfigRequest,
    db: Session = Depends(get_db)
):
    """
    Update an existing platform configuration
    
    This endpoint explicitly updates an existing platform configuration.
    The configuration must already exist for the specified tenant/department.
    """
    try:
        # Validate platform
        supported_platforms = PlatformConfigManager.get_supported_platforms()
        if request.platform not in supported_platforms:
            raise HTTPException(
                status_code=400, 
                detail=f"Unsupported platform: {request.platform}. Supported platforms: {supported_platforms}"
            )
        
        # Validate required fields
        validation = PlatformConfigManager.validate_config(request.platform, request.config)
        if not validation["valid"]:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required configuration fields for {request.platform}: {validation['missing_keys']}"
            )
        
        # Find existing integration
        existing_integration = db.query(Integration).filter(
            Integration.platform == request.platform,
            Integration.tenant_id == request.tenant_id,
            Integration.department_id == request.department_id,
            Integration.is_active == True
        ).first()
        
        if not existing_integration:
            raise HTTPException(
                status_code=404,
                detail=f"No active {request.platform} configuration found for tenant {request.tenant_id}"
            )
        
        # Update existing integration
        existing_integration.config = request.config
        existing_integration.is_active = request.is_active
        if request.start_date:
            existing_integration.start_date = datetime.fromisoformat(request.start_date.replace('Z', '+00:00'))
        if request.end_date:
            existing_integration.end_date = datetime.fromisoformat(request.end_date.replace('Z', '+00:00'))
        existing_integration.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(existing_integration)
        
        return PlatformConfigResponse(
            id=existing_integration.id,
            platform=existing_integration.platform,
            tenant_id=existing_integration.tenant_id,
            department_id=existing_integration.department_id,
            is_active=existing_integration.is_active,
            start_date=existing_integration.start_date.isoformat() if existing_integration.start_date else None,
            end_date=existing_integration.end_date.isoformat() if existing_integration.end_date else None,
            config=existing_integration.config or {},
            created_at=existing_integration.created_at.isoformat() if existing_integration.created_at else None,
            updated_at=existing_integration.updated_at.isoformat() if existing_integration.updated_at else None
        )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating platform: {str(e)}")


@router.get("/platform-config", response_model=PlatformListResponse)
async def list_platform_configs(
    tenant_id: int,
    platform: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List all platform configurations for a tenant"""
    try:
        query = db.query(Integration).filter(
            Integration.tenant_id == tenant_id,
            Integration.is_active == True
        )
        
        if platform:
            query = query.filter(Integration.platform == platform)
        
        integrations = query.all()
        
        platforms = []
        for integration in integrations:
            platforms.append(PlatformConfigResponse(
                id=integration.id,
                platform=integration.platform,
                tenant_id=integration.tenant_id,
                department_id=integration.department_id,
                is_active=integration.is_active,
                start_date=integration.start_date.isoformat() if integration.start_date else None,
                end_date=integration.end_date.isoformat() if integration.end_date else None,
                config=integration.config or {},
                created_at=integration.created_at.isoformat() if integration.created_at else None,
                updated_at=integration.updated_at.isoformat() if integration.updated_at else None
            ))
        
        return PlatformListResponse(
            platforms=platforms,
            total=len(platforms)
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing platform configs: {str(e)}")


@router.delete("/platform-config/{platform}")
async def delete_platform_config(
    platform: str,
    tenant_id: int,
    department_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Delete platform configuration (soft delete)"""
    try:
        query = db.query(Integration).filter(
            Integration.platform == platform,
            Integration.tenant_id == tenant_id,
            Integration.is_active == True
        )
        
        if department_id:
            query = query.filter(Integration.department_id == department_id)
        
        integration = query.first()
        
        if not integration:
            raise HTTPException(
                status_code=404,
                detail=f"No active {platform} configuration found for tenant {tenant_id}"
            )
        
        integration.is_active = False
        db.commit()
        
        return {"status": "success", "message": f"{platform} configuration deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting platform config: {str(e)}")


@router.get("/platforms/supported")
async def get_supported_platforms():
    """Get list of supported platforms"""
    platforms = PlatformConfigManager.get_supported_platforms()
    return {
        "platforms": platforms,
        "total": len(platforms)
    }


@router.get("/phone-numbers/status")
async def get_phone_numbers_status(
    tenant_id: int,
    department_id: Optional[int] = None,
    waba_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get status of phone numbers connected to WhatsApp Business API"""
    try:
        # Find WhatsApp integration for the tenant/department
        query = db.query(Integration).filter(
            Integration.platform == "whatsapp",
            Integration.tenant_id == tenant_id,
            Integration.is_active == True
        )
        
        if department_id:
            query = query.filter(Integration.department_id == department_id)
        
        integration = query.first()
        
        if not integration:
            raise HTTPException(
                status_code=404,
                detail=f"No active WhatsApp integration found for tenant {tenant_id}"
            )
        
        # Get integration config
        config = integration.config or {}
        access_token = config.get("access_token")
        phone_number_id = config.get("phone_number_id")
        
        if not access_token:
            raise HTTPException(
                status_code=400,
                detail="No access token found in WhatsApp integration configuration"
            )
        
        # Create WhatsApp service
        from integrations.whatsapp.whatsapp_service import WhatsAppService
        whatsapp_service = WhatsAppService(
            access_token=access_token,
            phone_number_id=phone_number_id or "",
            verify_token=config.get("verify_token", "")
        )
        
        # Try to get phone numbers status (all numbers in WABA)
        result = await whatsapp_service.get_phone_numbers_status(waba_id)
        
        if result["success"]:
            return {
                "success": True,
                "tenant_id": tenant_id,
                "department_id": department_id,
                "integration_id": integration.id,
                "phone_numbers": result["phone_numbers"],
                "total_count": result["total_count"],
                "account_id": result["account_id"],
                "status": result["status"],
                "raw_data": result["data"],
                "type": "waba_all_numbers"
            }
        else:
            # Fallback to single phone number status
            print(f"WABA phone numbers failed, trying single phone number: {result.get('error')}")
            single_result = await whatsapp_service.get_single_phone_number_status()
            
            if single_result["success"]:
                return {
                    "success": True,
                    "tenant_id": tenant_id,
                    "department_id": department_id,
                    "integration_id": integration.id,
                    "phone_numbers": [single_result["phone_number"]],
                    "total_count": 1,
                    "account_id": single_result["account_id"],
                    "status": single_result["status"],
                    "raw_data": single_result["data"],
                    "type": "single_phone_number"
                }
            else:
                raise HTTPException(
                    status_code=500,
                    detail=f"Error getting phone number status: {single_result.get('error', 'Unknown error')}"
                )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error checking phone numbers status: {str(e)}")