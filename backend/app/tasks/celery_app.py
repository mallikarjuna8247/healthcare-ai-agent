"""Celery application configuration."""

import os
from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

# Create Celery app
celery_app = Celery(
    "healthcare_ai_agent",
    broker=os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0"),
    include=[
        "app.tasks.document_tasks",
    ],
)

# Configuration
celery_app.conf.update(
    # Serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    # Timezone
    timezone="UTC",
    enable_utc=True,
    # Task tracking
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    # Worker
    worker_prefetch_multiplier=4,
    worker_max_tasks_per_child=100,
    # Result backend
    result_expires=3600,  # 1 hour
    result_compression="gzip",
    # Beat schedule
    beat_schedule={
        "cleanup-old-documents": {
            "task": "app.tasks.document_tasks.cleanup_old_documents",
            "schedule": crontab(hour=2, minute=0),  # Daily at 2 AM
        },
        "retry-failed-documents": {
            "task": "app.tasks.document_tasks.retry_failed_documents",
            "schedule": crontab(minute="*/15"),  # Every 15 minutes
        },
    },
)

# Auto-discover tasks
celery_app.autodiscover_tasks()


@celery_app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task for testing."""
    print(f"Request: {self.request!r}")