from django.urls import path
from .views import AnalyticsSummaryExportView, LeadsExportView

reports_urlpatterns = [
    path("leads/export/", LeadsExportView.as_view(), name="reports-leads-export"),
    path("analytics/export/", AnalyticsSummaryExportView.as_view(), name="reports-analytics-export"),
]
