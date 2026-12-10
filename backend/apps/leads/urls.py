from django.urls import path
from .views import (
    CampaignListView,
    CompanyDetailView,
    CompanyListView,
    DuplicateListView,
    DuplicateResolveView,
    LeadDetailView,
    LeadListCreateView,
    MarketingSourceListView,
)

lead_urlpatterns = [
    path("", LeadListCreateView.as_view(), name="lead-list-create"),
    path("<uuid:lead_id>/", LeadDetailView.as_view(), name="lead-detail"),
]

company_urlpatterns = [
    path("", CompanyListView.as_view(), name="company-list"),
    path("<uuid:company_id>/", CompanyDetailView.as_view(), name="company-detail"),
]

duplicate_urlpatterns = [
    path("", DuplicateListView.as_view(), name="duplicate-list"),
    path("<uuid:duplicate_id>/resolve/", DuplicateResolveView.as_view(), name="duplicate-resolve"),
]

reference_urlpatterns = [
    path("campaigns/", CampaignListView.as_view(), name="campaign-list"),
    path("sources/", MarketingSourceListView.as_view(), name="source-list"),
]
