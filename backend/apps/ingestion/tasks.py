import logging
from celery import shared_task
from django.conf import settings
from django.utils import timezone
from .models import ProcessingJob, ProcessingLog, UploadedFile

logger = logging.getLogger(__name__)


def append_job_log(
    job: ProcessingJob,
    stage: str,
    message: str,
    level: str = ProcessingLog.Level.INFO,
    details: dict | None = None,
) -> ProcessingLog:
    return ProcessingLog.objects.create(
        organization=job.organization,
        processing_job=job,
        level=level,
        stage=stage,
        message=message,
        details_json=details or {},
    )


@shared_task(bind=True, max_retries=3)
def process_uploaded_file_task(self, job_id: str) -> dict:
    from apps.extraction.pipeline import run_full_extraction_pipeline

    job = ProcessingJob.objects.select_related("uploaded_file", "organization").get(id=job_id)
    job.status = ProcessingJob.Status.RUNNING
    job.started_at = timezone.now()
    job.progress_pct = 5
    job.save(update_fields=["status", "started_at", "progress_pct"])

    uploaded = job.uploaded_file
    uploaded.status = UploadedFile.Status.PROCESSING
    uploaded.save(update_fields=["status"])

    try:
        summary = run_full_extraction_pipeline(job)
        job.status = (
            ProcessingJob.Status.PARTIAL
            if summary.get("warnings")
            else ProcessingJob.Status.COMPLETED
        )
        job.progress_pct = 100
        job.completed_at = timezone.now()
        job.save(update_fields=["status", "progress_pct", "completed_at"])

        uploaded.status = (
            UploadedFile.Status.PARTIAL
            if summary.get("warnings")
            else UploadedFile.Status.PROCESSED
        )
        uploaded.save(update_fields=["status"])
        return summary
    except Exception as exc:
        logger.exception("Processing job %s failed", job_id)
        job.status = ProcessingJob.Status.FAILED
        job.error_summary = str(exc)
        job.completed_at = timezone.now()
        job.save(update_fields=["status", "error_summary", "completed_at"])

        uploaded.status = UploadedFile.Status.FAILED
        uploaded.error_message = str(exc)
        uploaded.save(update_fields=["status", "error_message"])
        append_job_log(job, "PIPELINE", f"Pipeline failed: {exc}", level=ProcessingLog.Level.ERROR)
        raise


def dispatch_processing_job(job: ProcessingJob) -> str:
    """Enqueue Celery task; if broker is unavailable in local dev/test, execute synchronously and log."""
    if getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False):
        res = process_uploaded_file_task.apply(args=[str(job.id)])
        job.celery_task_id = str(res.id or "eager")
        job.save(update_fields=["celery_task_id"])
        return job.celery_task_id

    try:
        async_res = process_uploaded_file_task.delay(str(job.id))
        job.celery_task_id = str(async_res.id)
        job.save(update_fields=["celery_task_id"])
        return job.celery_task_id
    except Exception as exc:
        append_job_log(
            job,
            "DISPATCH",
            f"Celery broker unreachable ({exc}); running pipeline synchronously in-process.",
            level=ProcessingLog.Level.WARNING,
        )
        res = process_uploaded_file_task.apply(args=[str(job.id)])
        job.celery_task_id = str(res.id or "sync-fallback")
        job.save(update_fields=["celery_task_id"])
        return job.celery_task_id
