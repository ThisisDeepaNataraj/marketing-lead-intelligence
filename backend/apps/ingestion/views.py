import hashlib
import uuid
from pathlib import Path
from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.audit import record_audit_log
from apps.accounts.permissions import HasOrganizationAccess, IsOrgAnalystOrAdmin, OrganizationScopedMixin
from .models import ProcessingJob, ProcessingLog, UploadedFile
from .parsers import parse_document
from .serializers import ProcessingJobSerializer, ProcessingLogSerializer, UploadedFileSerializer
from .tasks import dispatch_processing_job
from .validators import validate_uploaded_file


class UploadListCreateView(OrganizationScopedMixin, APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsOrgAnalystOrAdmin()]
        return [HasOrganizationAccess()]

    def get(self, request):
        qs = self.filter_queryset_by_org(UploadedFile.objects.all())
        paginator = generics.ListAPIView.pagination_class()
        page = paginator.paginate_queryset(qs, request, view=self)
        serializer = UploadedFileSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        org = self.get_organization()
        files = request.FILES.getlist("files")
        if "file" in request.FILES and not files:
            files = [request.FILES["file"]]

        pasted_text = (request.data.get("pasted_text") or "").strip()
        pasted_title = (request.data.get("title") or "pasted_notes.txt").strip()
        auto_process = str(request.data.get("auto_process", "true")).lower() in ("1", "true", "yes")

        if not files and not pasted_text:
            return Response(
                {"detail": "Provide at least one file or pasted_text."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        org_dir = Path(settings.MEDIA_ROOT) / "uploads" / str(org.id)
        org_dir.mkdir(parents=True, exist_ok=True)
        created_items: list[UploadedFile] = []

        for f in files:
            file_type, safe_name, sha256_hash = validate_uploaded_file(f)
            ext = Path(safe_name).suffix.lower() or ".bin"
            stored_name = f"{uuid.uuid4()}{ext}"
            dest_path = org_dir / stored_name
            with open(dest_path, "wb") as out:
                for chunk in f.chunks():
                    out.write(chunk)

            preview = ""
            try:
                parsed = parse_document(dest_path, file_type)
                preview = parsed.preview_text
            except Exception as exc:
                preview = f"[Preview unavailable: {exc}]"

            record = UploadedFile.objects.create(
                organization=org,
                uploaded_by=request.user,
                original_filename=safe_name,
                storage_path=str(dest_path),
                file_type=file_type,
                mime_type=getattr(f, "content_type", "") or "",
                file_size_bytes=f.size,
                sha256_hash=sha256_hash,
                raw_text_preview=preview,
                status=UploadedFile.Status.UPLOADED,
            )
            created_items.append(record)
            record_audit_log(
                request,
                action="FILE_UPLOADED",
                resource_type="UploadedFile",
                resource_id=str(record.id),
                organization=org,
                metadata={"filename": safe_name, "file_type": file_type, "size": f.size},
            )

        if pasted_text:
            raw_bytes = pasted_text.encode("utf-8")
            if len(raw_bytes) > settings.MAX_UPLOAD_SIZE_BYTES:
                return Response(
                    {"detail": "Pasted text exceeds maximum allowed size."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
            stored_name = f"{uuid.uuid4()}.txt"
            dest_path = org_dir / stored_name
            dest_path.write_bytes(raw_bytes)
            safe_title = pasted_title if pasted_title.endswith(".txt") else f"{pasted_title}.txt"
            record = UploadedFile.objects.create(
                organization=org,
                uploaded_by=request.user,
                original_filename=safe_title,
                storage_path=str(dest_path),
                file_type=UploadedFile.FileType.TEXT,
                mime_type="text/plain",
                file_size_bytes=len(raw_bytes),
                sha256_hash=sha256_hash,
                raw_text_preview=pasted_text[:2000],
                status=UploadedFile.Status.UPLOADED,
            )
            created_items.append(record)
            record_audit_log(
                request,
                action="TEXT_INGESTED",
                resource_type="UploadedFile",
                resource_id=str(record.id),
                organization=org,
                metadata={"filename": safe_title, "size": len(raw_bytes)},
            )

        if auto_process:
            for item in created_items:
                job = ProcessingJob.objects.create(
                    organization=org,
                    uploaded_file=item,
                    job_type=ProcessingJob.JobType.FULL_PIPELINE,
                    status=ProcessingJob.Status.QUEUED,
                )
                item.status = UploadedFile.Status.QUEUED
                item.save(update_fields=["status"])
                dispatch_processing_job(job)

        # Refresh from DB after potential synchronous/eager dispatch
        refreshed = UploadedFile.objects.filter(id__in=[i.id for i in created_items])
        return Response(
            UploadedFileSerializer(refreshed, many=True).data,
            status=status.HTTP_201_CREATED,
        )


class UploadDetailView(OrganizationScopedMixin, APIView):
    def get_permissions(self):
        if self.request.method == "DELETE":
            return [IsOrgAnalystOrAdmin()]
        return [HasOrganizationAccess()]

    def get(self, request, upload_id):
        org = self.get_organization()
        upload = get_object_or_404(UploadedFile, id=upload_id, organization=org)
        return Response(UploadedFileSerializer(upload).data)

    def delete(self, request, upload_id):
        org = self.get_organization()
        upload = get_object_or_404(UploadedFile, id=upload_id, organization=org)
        path = Path(upload.storage_path)
        if path.exists():
            path.unlink(missing_ok=True)
        filename = upload.original_filename
        upload.delete()
        record_audit_log(
            request,
            action="FILE_DELETED",
            resource_type="UploadedFile",
            resource_id=str(upload_id),
            organization=org,
            metadata={"filename": filename},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class StartProcessingView(OrganizationScopedMixin, APIView):
    permission_classes = [IsOrgAnalystOrAdmin]

    def post(self, request):
        org = self.get_organization()
        upload_ids = request.data.get("upload_ids") or []
        if isinstance(upload_ids, str):
            upload_ids = [upload_ids]
        if not upload_ids:
            return Response(
                {"detail": "Provide upload_ids list."}, status=status.HTTP_400_BAD_REQUEST
            )
        uploads = list(UploadedFile.objects.filter(organization=org, id__in=upload_ids))
        if not uploads:
            return Response(
                {"detail": "No authorized uploads found."}, status=status.HTTP_404_NOT_FOUND
            )
        jobs = []
        for upload in uploads:
            job = ProcessingJob.objects.create(
                organization=org,
                uploaded_file=upload,
                job_type=ProcessingJob.JobType.FULL_PIPELINE,
                status=ProcessingJob.Status.QUEUED,
            )
            upload.status = UploadedFile.Status.QUEUED
            upload.save(update_fields=["status"])
            dispatch_processing_job(job)
            job.refresh_from_db()
            jobs.append(job)
        return Response(ProcessingJobSerializer(jobs, many=True).data, status=status.HTTP_202_ACCEPTED)


class ProcessingJobListView(OrganizationScopedMixin, generics.ListAPIView):
    serializer_class = ProcessingJobSerializer

    def get_queryset(self):
        return self.filter_queryset_by_org(
            ProcessingJob.objects.select_related("uploaded_file").all()
        )


class ProcessingJobDetailView(OrganizationScopedMixin, APIView):
    def get(self, request, job_id):
        org = self.get_organization()
        job = get_object_or_404(
            ProcessingJob.objects.select_related("uploaded_file"), id=job_id, organization=org
        )
        return Response(ProcessingJobSerializer(job).data)


class ProcessingJobLogsView(OrganizationScopedMixin, APIView):
    def get(self, request, job_id):
        org = self.get_organization()
        job = get_object_or_404(ProcessingJob, id=job_id, organization=org)
        logs = ProcessingLog.objects.filter(processing_job=job, organization=org)
        return Response(ProcessingLogSerializer(logs, many=True).data)


class ProcessingJobRetryView(OrganizationScopedMixin, APIView):
    permission_classes = [IsOrgAnalystOrAdmin]

    def post(self, request, job_id):
        org = self.get_organization()
        job = get_object_or_404(ProcessingJob, id=job_id, organization=org)
        job.retry_count += 1
        job.status = ProcessingJob.Status.QUEUED
        job.error_summary = ""
        job.save(update_fields=["retry_count", "status", "error_summary"])
        dispatch_processing_job(job)
        job.refresh_from_db()
        return Response(ProcessingJobSerializer(job).data)
