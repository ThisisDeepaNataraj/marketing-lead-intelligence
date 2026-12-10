from django.urls import path
from .views import AIInsightsView, NaturalLanguageSearchView

intelligence_urlpatterns = [
    path("search/nl/", NaturalLanguageSearchView.as_view(), name="nl-search"),
    path("insights/generate/", AIInsightsView.as_view(), name="ai-insights"),
]
