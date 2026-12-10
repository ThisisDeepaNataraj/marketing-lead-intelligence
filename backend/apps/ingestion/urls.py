from django.urls import path
from .views import (
    ProcessingJobDetailView,
    ProcessingJobListView,
    ProcessingJobLogsView,
    ProcessingJobRetryView,
    StartProcessingView,
    UploadDetailView,
    UploadListCreateView,
)

upload_urlpatterns = [
    path("", UploadListCreateView.as_view(), name="upload-list-create"),
    path("<uuid:upload_id>/", UploadDetailView.as_view(), name="upload-detail"),
]

processing_urlpatterns = [
    path("start/", StartProcessingView.as_view(), name="processing-start"),
    path("jobs/", ProcessingJobListView.as_view(), name="processing-job-list"),
    path("jobs/<uuid:job_id>/", ProcessingJobDetailView.as_view(), name="processing-job-detail"),
    path("jobs/<uuid:job_id>/logs/", ProcessingJobLogsView.as_view(), name="processing-job-logs"),
    path("jobs/<uuid:job_id>/retry/", ProcessingJobRetryView.as_view(), name="processing-job-retry"),
]
