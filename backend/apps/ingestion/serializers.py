from rest_framework import serializers
from .models import ProcessingJob, ProcessingLog, UploadedFile


class ProcessingLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProcessingLog
        fields = ["id", "level", "stage", "message", "details_json", "created_at"]


class ProcessingJobSerializer(serializers.ModelSerializer):
    uploaded_file_name = serializers.CharField(source="uploaded_file.original_filename", read_only=True)

    class Meta:
        model = ProcessingJob
        fields = [
            "id",
            "uploaded_file",
            "uploaded_file_name",
            "celery_task_id",
            "job_type",
            "status",
            "progress_pct",
            "records_extracted",
            "entities_created",
            "relationships_created",
            "duplicates_found",
            "retry_count",
            "error_summary",
            "started_at",
            "completed_at",
            "created_at",
        ]


class UploadedFileSerializer(serializers.ModelSerializer):
    latest_job_id = serializers.SerializerMethodField()
    latest_job_status = serializers.SerializerMethodField()

    class Meta:
        model = UploadedFile
        fields = [
            "id",
            "original_filename",
            "file_type",
            "mime_type",
            "file_size_bytes",
            "sha256_hash",
            "raw_text_preview",
            "status",
            "error_message",
            "created_at",
            "latest_job_id",
            "latest_job_status",
        ]

    def get_latest_job_id(self, obj):
        job = obj.processing_jobs.first()
        return str(job.id) if job else None

    def get_latest_job_status(self, obj):
        job = obj.processing_jobs.first()
        return job.status if job else None
