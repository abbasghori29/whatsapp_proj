from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from models.integration import Integration
from integrations.whatsapp.whatsapp_service import WhatsAppService


class PlatformServiceFactory:
    """Factory for creating platform-specific services"""
    
    @staticmethod
    def create_service(platform: str, config: Dict[str, Any]):
        """Create service based on platform and config"""
        
        if platform == "whatsapp":
            return WhatsAppService(
                access_token=config.get("access_token"),
                phone_number_id=config.get("phone_number_id"),
                verify_token=config.get("verify_token")
            )
        elif platform == "instagram":
            # TODO: Implement Instagram service
            raise NotImplementedError("Instagram service not implemented yet")
        elif platform == "telegram":
            # TODO: Implement Telegram service
            raise NotImplementedError("Telegram service not implemented yet")
        elif platform == "facebook":
            # TODO: Implement Facebook service
            raise NotImplementedError("Facebook service not implemented yet")
        else:
            raise ValueError(f"Unsupported platform: {platform}")
    
    @staticmethod
    def get_integration_config(db: Session, platform: str, tenant_id: int, department_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """Get platform configuration from database"""
        
        query = db.query(Integration).filter(
            Integration.platform == platform,
            Integration.tenant_id == tenant_id,
            Integration.is_active == True
        )
        
        if department_id:
            query = query.filter(Integration.department_id == department_id)
        
        integration = query.first()
        
        if not integration:
            return None
        
        # Get config from integration
        config = integration.config or {}
        
        return config
    
    @staticmethod
    def create_service_from_db(db: Session, platform: str, tenant_id: int, department_id: Optional[int] = None):
        """Create service using configuration from database"""
        
        config = PlatformServiceFactory.get_integration_config(db, platform, tenant_id, department_id)
        
        if not config:
            raise ValueError(f"No active {platform} integration found for tenant {tenant_id}")
        
        return PlatformServiceFactory.create_service(platform, config)


class PlatformConfigManager:
    """Manages platform-specific configurations"""
    
    @staticmethod
    def get_required_fields(platform: str) -> list:
        """Get required configuration fields for a platform"""
        required_fields = {
            "whatsapp": ["access_token", "phone_number_id"],
            "instagram": ["access_token", "page_id"],
            "telegram": ["bot_token"],
            "facebook": ["page_access_token", "page_id"]
        }
        return required_fields.get(platform, [])
    
    @staticmethod
    def validate_config(platform: str, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate platform-specific configuration"""
        required_keys = PlatformConfigManager.get_required_fields(platform)
        missing_keys = [key for key in required_keys if key not in config_data]
        
        return {
            "valid": len(missing_keys) == 0,
            "missing_keys": missing_keys,
            "platform": platform
        }
    
    @staticmethod
    def get_supported_platforms() -> list:
        """Get list of supported platforms"""
        return ["whatsapp", "instagram", "telegram", "facebook"] 