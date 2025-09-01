from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List


class PlatformConfigRequest(BaseModel):
    """Flexible platform configuration request with optional date ranges"""
    platform: str = Field(..., description="Platform name (whatsapp, instagram, telegram, etc.)")
    tenant_id: int = Field(..., description="Tenant ID for the integration")
    department_id: Optional[int] = Field(None, description="Department ID (only for WhatsApp)")
    config: Dict[str, Any] = Field(..., description="Platform-specific configuration (access_token, phone_number_id, etc.)")
    is_active: bool = Field(True, description="Whether the integration is active")
    start_date: Optional[str] = Field(None, description="Integration start date in ISO format (e.g., 2025-08-01T00:00:00Z)")
    end_date: Optional[str] = Field(None, description="Integration end date in ISO format (e.g., 2025-12-31T23:59:59Z)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "platform": "whatsapp",
                "tenant_id": 2,
                "department_id": 1,
                "is_active": True,
                "start_date": "2025-08-01T00:00:00Z",
                "end_date": "2025-12-31T23:59:59Z",
                "config": {
                    "access_token": "EAFk8Dsd7HaIBPLvmkowoQgGIP7bxRabEhiQwg84ZBPVZBgmGAHKtCgHVZCpoZA1qTtMQg30plyfYYZBnLqxUth8oEZAZAjslB5HiKrh47N6cUjBVZAV4ugBOthsh91Kf2WI8wuMJZBcnpxHwMCAY3tvU1Mynp5E4eb5B96XzxN2pZAKVExhuTZCfkZA76PkQVxaODZCrqI8KsV8Dpv9m3KBwNoZBGPRxgKFibbdXw0G0LJ8Na7",
                    "phone_number_id": "769725016217980",
                    "waba_id": "769725016217980",
                    "verify_token": "abbas",
                    "phone_number": "+923134880875",
                    "webhook_url": "https://3ba14692f5ed.ngrok-free.app/webhook"
                }
            }
        }


class PlatformConfigResponse(BaseModel):
    """Platform configuration response"""
    id: int
    platform: str
    tenant_id: int
    department_id: Optional[int]
    is_active: bool
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    config: Dict[str, Any]
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class PlatformListResponse(BaseModel):
    """List of platform configurations"""
    platforms: List[PlatformConfigResponse]
    total: int


class PlatformServiceRequest(BaseModel):
    """Request for platform-specific operations"""
    tenant_id: int
    department_id: Optional[int] = None
    platform: str
    platform_config: Dict[str, Any] = {}
    
    class Config:
        json_schema_extra = {
            "example": {
                "tenant_id": 2,
                "department_id": 1,
                "platform": "whatsapp",
                "platform_config": {
                    "department_id": 1
                }
            }
        } 