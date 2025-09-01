from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from fastapi.responses import PlainTextResponse
import json
import logging

from core.database import get_db
from models.integration import Integration
from services.platform_factory import PlatformServiceFactory

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Webhooks"])


@router.get("/webhook")
async def verify_webhook(request: Request, db: Session = Depends(get_db)):
    """Verify webhook for any platform"""
    query_params = dict(request.query_params)
    
    logger.info(f"Webhook verification request: {query_params}")
    
    # Find integration based on verify token
    integrations = db.query(Integration).filter(
        Integration.is_active == True
    ).all()
    
    # Find integration with matching verify token in config
    integration = None
    for integ in integrations:
        if integ.config and integ.config.get("verify_token") == query_params.get("hub.verify_token"):
            integration = integ
            break
    
    if not integration:
        logger.error(f"No integration found for verify token: {query_params.get('hub.verify_token')}")
        raise HTTPException(status_code=403, detail="Invalid verify token")
    
    logger.info(f"Found integration: {integration.id} for platform: {integration.platform}")
    
    # Create platform service using factory
    try:
        platform_service = PlatformServiceFactory.create_service_from_db(
            db, integration.platform, integration.tenant_id, integration.department_id
        )
        
        if not platform_service:
            logger.error(f"Failed to create {integration.platform} service")
            raise HTTPException(status_code=500, detail="Failed to create platform service")
        
        # Verify webhook
        if await platform_service.verify_webhook(query_params):
            challenge = query_params.get("hub.challenge")
            logger.info(f"Webhook verification successful, returning challenge: {challenge}")
            return PlainTextResponse(content=challenge)
        
        logger.error("Webhook verification failed")
        raise HTTPException(status_code=403, detail="Verification failed")
        
    except Exception as e:
        logger.error(f"Error during webhook verification: {str(e)}")
        raise HTTPException(status_code=500, detail="Webhook verification error")


@router.post("/webhook")
async def receive_webhook(request: Request, db: Session = Depends(get_db)):
    """Receive webhook messages from any platform"""
    try:
        # Parse webhook payload
        payload = await request.json()
        
        logger.info(f"Received webhook payload: {json.dumps(payload, indent=2)}")
        
        # Extract platform-specific identifier from payload
        platform_identifier = None
        platform = None
        
        # Try to identify platform and get identifier
        if "object" in payload:
            if payload["object"] == "whatsapp_business_account":
                platform = "whatsapp"
                # Extract phone number ID from WhatsApp payload
                for entry in payload.get("entry", []):
                    for change in entry.get("changes", []):
                        platform_identifier = change.get("value", {}).get("metadata", {}).get("phone_number_id")
                        break
                    if platform_identifier:
                        break
            elif payload["object"] == "instagram":
                platform = "instagram"
                # Extract page ID from Instagram payload
                for entry in payload.get("entry", []):
                    for change in entry.get("changes", []):
                        platform_identifier = change.get("value", {}).get("metadata", {}).get("page_id")
                        break
                    if platform_identifier:
                        break
        
        if not platform_identifier or not platform:
            logger.error("Could not identify platform or platform identifier from webhook payload")
            return {"status": "error", "message": "Could not identify platform from payload"}
        
        # Find integration that matches the platform identifier
        integrations = db.query(Integration).filter(
            Integration.platform == platform,
            Integration.is_active == True
        ).all()
        
        # Find the integration that matches the platform identifier
        integration = None
        for integration_candidate in integrations:
            if integration_candidate.config:
                if platform == "whatsapp" and integration_candidate.config.get("phone_number_id") == platform_identifier:
                    integration = integration_candidate
                    break
                elif platform == "instagram" and integration_candidate.config.get("page_id") == platform_identifier:
                    integration = integration_candidate
                    break
        
        if not integration:
            logger.error(f"No active {platform} integration found for identifier: {platform_identifier}")
            return {"status": "error", "message": "No active integration found"}
        
        # Create platform service using factory
        try:
            platform_service = PlatformServiceFactory.create_service_from_db(
                db, platform, integration.tenant_id, integration.department_id
            )
            
            if not platform_service:
                logger.error(f"Failed to create {platform} service for identifier: {platform_identifier}")
                return {"status": "error", "message": "Failed to create platform service"}
            
            # Process webhook
            result = await platform_service.process_webhook(payload, db)
            
            logger.info(f"Webhook processing result: {result}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error processing webhook: {str(e)}")
            return {"status": "error", "message": str(e)}
        
    except Exception as e:
        logger.error(f"Error processing webhook: {str(e)}")
        return {"status": "error", "message": str(e)} 