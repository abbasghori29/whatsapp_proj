from fastapi import APIRouter
from typing import Dict, Any

router = APIRouter()

# All attachment cleanup endpoints removed - using automatic Celery-based cleanup
# Automatic cleanup runs daily at 2:00 AM UTC via Celery Beat scheduler
# Retention period: 30 days for all attachments (patient and outgoing) 