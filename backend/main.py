from fastapi import FastAPI, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse
import uvicorn
from sqlalchemy.exc import SQLAlchemyError
from routers import tenant, ai, user, department, ai_config, role, permission, knowledge_base, vector_db_config, inbox, chat, attachments, platform_config, webhook, conversation, auth
# Import Celery configuration
from config.celery_config import celery_app
# Import role seeding service
from services.role_seeding_service import RoleSeedingService
from core.database import get_db
import logging

app = FastAPI(title="WhatsApp CRM Backend API")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    logger.info("🚀 WhatsApp CRM Backend starting up...")
    logger.info("📅 Automatic attachment cleanup is configured to run daily at 2:00 AM")
    logger.info("🔄 Celery worker and beat scheduler should be running for automatic cleanup")
    
    # Seed predefined roles on startup
    try:
        logger.info("🔐 Seeding predefined roles...")
        # Get a database session for role seeding
        db = next(get_db())
        success = RoleSeedingService.ensure_roles_exist(db)
        if success:
            logger.info("✅ Role seeding completed successfully")
        else:
            logger.warning("⚠️  Role seeding encountered issues")
        db.close()
    except Exception as e:
        logger.error(f"❌ Error during role seeding: {str(e)}")
        logger.info("🔄 Continuing startup despite role seeding error...")

@app.on_event("shutdown") 
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("🛑 WhatsApp CRM Backend shutting down...")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(tenant.router, prefix="/api/tenant", tags=["Tenant"])
app.include_router(user.router, prefix="/api/user", tags=["User"])

app.include_router(ai.router, prefix="/api/ai", tags=["AI"])
app.include_router(department.router, prefix="/api/department", tags=["Department"])
app.include_router(permission.router, prefix="/api/permission", tags=["Permission"])
app.include_router(ai_config.router, prefix="/api/ai-config", tags=["AI Configuration"])
app.include_router(role.router, prefix="/api/role", tags=["Role"])
app.include_router(knowledge_base.router, prefix="/api/knowledge-base", tags=["Knowledge Base"])
app.include_router(vector_db_config.router, prefix="/api", tags=["Vector Database Configuration"])

app.include_router(inbox.router, prefix="/api", tags=["Inbox"])
app.include_router(conversation.router, prefix="/api", tags=["Conversation"])
app.include_router(chat.router, prefix="/api")
app.include_router(attachments.router, tags=["Attachments"])
app.include_router(platform_config.router, prefix="/api", tags=["Platform Configuration"])
app.include_router(webhook.router, tags=["Webhooks"])
app.include_router(auth.router, prefix="/api/auth", tags=["OTP Authentication"])

@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request, exc):
    return JSONResponse(status_code=500, content={"detail": "Database Error"})

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
