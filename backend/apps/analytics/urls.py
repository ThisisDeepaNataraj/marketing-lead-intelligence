from django.urls import path
from .views import (
    AnalyticsDistributionsView,
    AnalyticsFunnelView,
    AnalyticsKPIView,
    AnalyticsTrendsView,
)

analytics_urlpatterns = [
    path("kpis/", AnalyticsKPIView.as_view(), name="analytics-kpis"),
    path("distributions/", AnalyticsDistributionsView.as_view(), name="analytics-distributions"),
    path("trends/", AnalyticsTrendsView.as_view(), name="analytics-trends"),
    path("funnel/", AnalyticsFunnelView.as_view(), name="analytics-funnel"),
]
