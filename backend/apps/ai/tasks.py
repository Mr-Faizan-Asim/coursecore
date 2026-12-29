import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(bind=True, acks_late=True, max_retries=0)
def run_ai_job(self, job_id: str) -> str:
    from .services import execute_job

    job = execute_job(job_id)
    return job.status


@shared_task
def purge_old_jobs() -> int:
    from .models import AIJob

    cutoff = timezone.now() - timedelta(days=settings.AI_JOB_RETENTION_DAYS)
    deleted, _ = AIJob.objects.filter(created_at__lt=cutoff).delete()
    logger.info("Purged %s AI jobs older than %s", deleted, cutoff.date())
    return deleted
