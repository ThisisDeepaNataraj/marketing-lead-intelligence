import uuid
from django.conf import settings
from django.db import models
from apps.accounts.models import Organization


class UploadedFile(models.Model):
    class FileType(models.TextChoices):
        CSV = "CSV", "CSV"
        XLSX = "XLSX", "Excel (XLSX)"
        XLS = "XLS", "Excel (XLS)"
        PDF = "PDF", "PDF"
        DOCX = "DOCX", "Word (DOCX)"
        TXT = "TXT", "Plain Text"
        TEXT = "TEXT", "Pasted Text"

    class Status(models.TextChoices):
        UPLOADED = "UPLOADED", "Uploaded"
        QUEUED = "QUEUED", "Queued"
        PROCESSING = "PROCESSING", "Processing"
        PROCESSED = "PROCESSED", "Processed"
        PARTIAL = "PARTIAL", "Partially Processed"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="uploaded_files"
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="uploaded_files",
    )
    original_filename = models.CharField(max_length=255)
    storage_path = models.CharField(max_length=500)
    file_type = models.CharField(max_length=12, choices=FileType.choices)
    mime_type = models.CharField(max_length=150, blank=True, default="")
    file_size_bytes = models.BigIntegerField(default=0)
    sha256_hash = models.CharField(max_length=64, db_index=True)
    raw_text_preview = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UPLOADED)
    error_message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "uploaded_files"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "-created_at"]),
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "sha256_hash"]),
        ]

    def __str__(self) -> str:
        return f"{self.original_filename} ({self.file_type})"


class ProcessingJob(models.Model):
    class JobType(models.TextChoices):
        FULL_PIPELINE = "FULL_PIPELINE", "Full Extraction & Graph Pipeline"
        INGEST = "INGEST", "Document Parsing"
        EXTRACT = "EXTRACT", "AI/NLP Extraction"
        CLEAN = "CLEAN", "Data Cleaning & Deduplication"
        GRAPH_SYNC = "GRAPH_SYNC", "Neo4j Graph Sync"

    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Queued"
        RUNNING = "RUNNING", "Running"
        COMPLETED = "COMPLETED", "Completed"
        PARTIAL = "PARTIAL", "Completed with Warnings"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="processing_jobs"
    )
    uploaded_file = models.ForeignKey(
        UploadedFile, on_delete=models.CASCADE, related_name="processing_jobs"
    )
    celery_task_id = models.CharField(max_length=150, blank=True, default="")
    job_type = models.CharField(max_length=24, choices=JobType.choices, default=JobType.FULL_PIPELINE)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    progress_pct = models.PositiveSmallIntegerField(default=0)
    records_extracted = models.PositiveIntegerField(default=0)
    entities_created = models.PositiveIntegerField(default=0)
    relationships_created = models.PositiveIntegerField(default=0)
    duplicates_found = models.PositiveIntegerField(default=0)
    retry_count = models.PositiveSmallIntegerField(default=0)
    error_summary = models.TextField(blank=True, default="")
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "processing_jobs"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "status", "-created_at"]),
            models.Index(fields=["uploaded_file", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"Job {self.id} [{self.status}]"


class ProcessingLog(models.Model):
    class Level(models.TextChoices):
        INFO = "INFO", "Info"
        WARNING = "WARNING", "Warning"
        ERROR = "ERROR", "Error"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="processing_logs"
    )
    processing_job = models.ForeignKey(
        ProcessingJob, on_delete=models.CASCADE, related_name="logs"
    )
    level = models.CharField(max_length=12, choices=Level.choices, default=Level.INFO)
    stage = models.CharField(max_length=64)
    message = models.TextField()
    details_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "processing_logs"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["processing_job", "created_at"]),
            models.Index(fields=["organization", "-created_at"]),
        ]
