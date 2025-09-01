from celery import current_app
from config.celery_config import celery_app
from core.database import SessionLocal, get_db
from services.attachment_service import AttachmentService
from sqlalchemy.orm import Session
import logging

logger = logging.getLogger(__name__)

@celery_app.task(bind=True, name='tasks.attachment_tasks.cleanup_expired_attachments_task')
def cleanup_expired_attachments_task(self):
    """
    Celery task to automatically cleanup expired attachments (older than 30 days).
    This task runs daily at 2:00 AM as configured in celery_config.py
    """
    try:
        # Create database session
        db = SessionLocal()
        
        # Initialize attachment service
        attachment_service = AttachmentService()
        
        # Perform cleanup
        deleted_count = None
        try:
            # Note: We need to make this synchronous since Celery doesn't handle async functions directly
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            deleted_count = loop.run_until_complete(
                attachment_service.cleanup_expired_attachments(db)
            )
            loop.close()
            
        except Exception as cleanup_error:
            logger.error(f"Error during attachment cleanup: {str(cleanup_error)}")
            raise cleanup_error
        
        finally:
            db.close()
        
        # Log successful cleanup
        logger.info(f"✅ Automatic cleanup completed: {deleted_count} expired attachments deleted")
        
        return {
            "status": "success", 
            "deleted_count": deleted_count,
            "message": f"Successfully cleaned up {deleted_count} expired attachments"
        }
        
    except Exception as e:
        logger.error(f"❌ Automatic attachment cleanup failed: {str(e)}")
        # Re-raise the exception so Celery marks the task as failed
        raise self.retry(exc=e, countdown=300, max_retries=3)  # Retry after 5 minutes, max 3 times


@celery_app.task(bind=True, name='tasks.attachment_tasks.manual_cleanup_trigger')
def manual_cleanup_trigger(self):
    """
    Manual trigger for attachment cleanup that can be called via API or admin interface
    """
    return cleanup_expired_attachments_task.apply_async()