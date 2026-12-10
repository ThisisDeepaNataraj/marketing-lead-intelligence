from django.urls import path
from .views import (
    GraphExplainView,
    GraphExploreView,
    GraphNodeExpandView,
    GraphSearchView,
    GraphStatsView,
    GraphSyncRetryView,
)

graph_urlpatterns = [
    path("", GraphExploreView.as_view(), name="graph-explore"),
    path("nodes/<str:node_id>/expand/", GraphNodeExpandView.as_view(), name="graph-node-expand"),
    path("search/", GraphSearchView.as_view(), name="graph-search"),
    path("stats/", GraphStatsView.as_view(), name="graph-stats"),
    path("sync/", GraphSyncRetryView.as_view(), name="graph-sync-retry"),
    path("explain/", GraphExplainView.as_view(), name="graph-explain"),
]
