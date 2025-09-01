from celery import Celery
from celery.schedules import crontab
from config.settings import settings
import os

# Create Celery instance
celery_app = Celery(
    "whatsapp_crm",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=['tasks.attachment_tasks']
)

# Configure Celery
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    result_expires=3600,
    result_backend_transport_options={
        'master_name': 'mymaster',
        'visibility_timeout': 3600,
    },
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)

# Configure periodic tasks (Celery Beat)
celery_app.conf.beat_schedule = {
    'cleanup-expired-attachments': {
        'task': 'tasks.attachment_tasks.cleanup_expired_attachments_task',
        'schedule': crontab(hour=2, minute=0),  # Run daily at 2:00 AM
        'options': {'queue': 'cleanup'}
    },
}

# Default queue for tasks
celery_app.conf.task_default_queue = 'default'
celery_app.conf.task_routes = {
    'tasks.attachment_tasks.cleanup_expired_attachments_task': {'queue': 'cleanup'},
}

if __name__ == '__main__':
    celery_app.start()