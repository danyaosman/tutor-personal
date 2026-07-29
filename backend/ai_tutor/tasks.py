import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "edu.settings")

import django
from django.apps import apps

if not apps.ready:
    django.setup()

import dramatiq
import logging
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from dramatiq.middleware import CurrentMessage

from ai_tutor.services.chunk_service import (
    PermanentResourceProcessingError,
    TransientResourceProcessingError,
    process_course_resource,
)
from courses.models import CourseResource, ResourceProcessingJob
from edu.task_queue import broker  # noqa: F401


logger = logging.getLogger(__name__)


def update_job_progress(job_id, progress_percent, current_step):
    ResourceProcessingJob.objects.filter(pk=job_id).update(
        progress_percent=max(0, min(100, progress_percent)),
        current_step=current_step,
        updated_at=timezone.now(),
    )


def mark_retry_state(job_id, error_message, final_attempt):
    ResourceProcessingJob.objects.filter(pk=job_id).update(
        status="failed" if final_attempt else "queued",
        current_step="Processing failed" if final_attempt else "Waiting to retry",
        error_message=error_message,
        updated_at=timezone.now(),
    )


def process_resource_job(job_id):
    """Idempotently process one resource and persist all user-visible state."""
    with transaction.atomic():
        job = (
            ResourceProcessingJob.objects.select_for_update()
            .select_related("resource")
            .get(pk=job_id)
        )
        if job.status == "completed":
            return
        if job.status == "processing":
            return
        job.status = "processing"
        job.progress_percent = 5
        job.current_step = "Starting resource processing"
        job.error_message = ""
        job.attempt_count += 1
        job.started_at = timezone.now()
        job.completed_at = None
        job.save(
            update_fields=[
                "status",
                "progress_percent",
                "current_step",
                "error_message",
                "attempt_count",
                "started_at",
                "completed_at",
                "updated_at",
            ]
        )
        resource = job.resource

    try:
        process_course_resource(
            resource,
            progress_callback=lambda progress, step: update_job_progress(
                job_id,
                progress,
                step,
            ),
        )
    except PermanentResourceProcessingError as exc:
        ResourceProcessingJob.objects.filter(pk=job_id).update(
            status="failed",
            progress_percent=0,
            current_step="The uploaded file could not be processed",
            error_message=str(exc),
            completed_at=timezone.now(),
            updated_at=timezone.now(),
        )
        return
    except TransientResourceProcessingError as exc:
        message = CurrentMessage.get_current_message()
        retries_so_far = int(message.options.get("retries", 0)) if message else 0
        final_attempt = retries_so_far >= settings.RESOURCE_JOB_MAX_RETRIES
        mark_retry_state(job_id, str(exc), final_attempt)
        raise
    except Exception as exc:
        message = CurrentMessage.get_current_message()
        retries_so_far = int(message.options.get("retries", 0)) if message else 0
        final_attempt = retries_so_far >= settings.RESOURCE_JOB_MAX_RETRIES
        mark_retry_state(
            job_id,
            "Something went wrong while preparing this resource. Please try again.",
            final_attempt,
        )
        raise

    ResourceProcessingJob.objects.filter(pk=job_id).update(
        status="completed",
        progress_percent=100,
        current_step="Resource is ready",
        error_message="",
        completed_at=timezone.now(),
        updated_at=timezone.now(),
    )


@dramatiq.actor(
    queue_name="resource_processing",
    max_retries=settings.RESOURCE_JOB_MAX_RETRIES,
    time_limit=settings.RESOURCE_JOB_TIME_LIMIT_MS,
    min_backoff=15_000,
    max_backoff=120_000,
)
def process_course_resource_task(job_id):
    # Keep the embedding model loaded for the lifetime of the dedicated worker.
    # Repeatedly unloading and reloading bge-m3 causes native memory growth on
    # Windows and makes consecutive resource jobs progressively less stable.
    process_resource_job(job_id)


def enqueue_resource_processing(job_id):
    return process_course_resource_task.send(job_id)


def dispatch_resource_job(job_id):
    """Enqueue after commit and persist a visible error if Redis is unavailable."""
    try:
        return enqueue_resource_processing(job_id)
    except Exception:
        logger.exception("Could not enqueue resource processing job %s.", job_id)
        ResourceProcessingJob.objects.filter(pk=job_id).update(
            status="failed",
            current_step="Processing could not start",
            error_message=(
                "Your file was uploaded, but we couldn't start preparing it. "
                "Please try again in a moment."
            ),
        )
        CourseResource.objects.filter(processing_job__pk=job_id).update(
            processing_status="failed"
        )
        return None
