from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from apps.accounts.urls import auth_urlpatterns, org_urlpatterns
from apps.analytics.urls import analytics_urlpatterns
from apps.graph.urls import graph_urlpatterns
from apps.ingestion.urls import processing_urlpatterns, upload_urlpatterns
from apps.intelligence.urls import intelligence_urlpatterns
from apps.leads.urls import (
    company_urlpatterns,
    duplicate_urlpatterns,
    lead_urlpatterns,
    reference_urlpatterns,
)
from apps.reports.urls import reports_urlpatterns


def health_check(_request):
    db_ok = True
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        db_ok = False
    return JsonResponse({"status": "ok" if db_ok else "degraded", "database": db_ok})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", health_check, name="health-check"),
    path("api/v1/auth/", include(auth_urlpatterns)),
    path("api/v1/orgs/", include(org_urlpatterns)),
    path("api/v1/uploads/", include(upload_urlpatterns)),
    path("api/v1/processing/", include(processing_urlpatterns)),
    path("api/v1/leads/", include(lead_urlpatterns)),
    path("api/v1/companies/", include(company_urlpatterns)),
    path("api/v1/duplicates/", include(duplicate_urlpatterns)),
    path("api/v1/graph/", include(graph_urlpatterns)),
    path("api/v1/analytics/", include(analytics_urlpatterns)),
    path("api/v1/reports/", include(reports_urlpatterns)),
    path("api/v1/", include(intelligence_urlpatterns)),
    path("api/v1/", include(reference_urlpatterns)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]
