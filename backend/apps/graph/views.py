from django.db.models import Q
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import IsOrgAnalystOrAdmin, OrganizationScopedMixin
from apps.extraction.models import ExtractedEntity, ExtractedRelationship
from apps.leads.models import Company, GraphSyncStatus, Lead
from .neo4j_service import Neo4jGraphService


class GraphExploreView(OrganizationScopedMixin, APIView):
    def get(self, request):
        org = self.get_organization()
        raw_types = (request.query_params.get("entity_types") or "").strip()
        entity_types = [t.strip().upper() for t in raw_types.split(",") if t.strip()] if raw_types else None
        search = request.query_params.get("search", "")
        limit = min(int(request.query_params.get("limit", 120)), 300)
        payload = Neo4jGraphService().query_graph(
            org, entity_types=entity_types, search=search, limit=limit
        )
        return Response(payload)


class GraphNodeExpandView(OrganizationScopedMixin, APIView):
    def get(self, request, node_id):
        org = self.get_organization()
        rels = ExtractedRelationship.objects.select_related(
            "source_entity", "target_entity", "source_file"
        ).filter(organization=org).filter(
            Q(source_entity_id=node_id)
            | Q(target_entity_id=node_id)
            | Q(source_entity__normalized_value=node_id)
            | Q(target_entity__normalized_value=node_id)
        )[:80]

        nodes_map = {}
        edges = []
        for rel in rels:
            for ent in (rel.source_entity, rel.target_entity):
                nid = str(ent.id)
                if nid not in nodes_map:
                    nodes_map[nid] = {
                        "id": nid,
                        "label": ent.raw_value,
                        "entity_type": ent.entity_type,
                        "pg_id": str(ent.linked_record_id or ent.id),
                        "source_files": [ent.source_file.original_filename] if ent.source_file else [],
                        "properties": {
                            "normalized_value": ent.normalized_value,
                            "confidence_score": ent.confidence_score,
                            "extraction_method": ent.extraction_method,
                            "source_snippet": ent.source_snippet,
                        },
                    }
            edges.append(
                {
                    "id": str(rel.id),
                    "source": str(rel.source_entity.id),
                    "target": str(rel.target_entity.id),
                    "label": rel.relationship_type,
                    "confidence": rel.confidence_score,
                    "snippet": rel.source_snippet,
                    "extraction_method": rel.extraction_method,
                }
            )
        return Response(Neo4jGraphService._format_payload(list(nodes_map.values()), edges, backend="postgres_fallback"))


class GraphSearchView(OrganizationScopedMixin, APIView):
    def get(self, request):
        org = self.get_organization()
        q = (request.query_params.get("q") or "").strip()
        if not q:
            return Response({"results": []})
        entities = ExtractedEntity.objects.filter(
            organization=org, raw_value__icontains=q
        ).select_related("source_file")[:40]
        return Response(
            {
                "results": [
                    {
                        "id": str(e.id),
                        "label": e.raw_value,
                        "entity_type": e.entity_type,
                        "confidence_score": e.confidence_score,
                        "source_file": e.source_file.original_filename if e.source_file else "",
                        "source_snippet": e.source_snippet,
                    }
                    for e in entities
                ]
            }
        )


class GraphStatsView(OrganizationScopedMixin, APIView):
    def get(self, request):
        org = self.get_organization()
        payload = Neo4jGraphService().query_graph(org, limit=300)
        sync_counts = {
            "leads_synced": Lead.objects.filter(organization=org, graph_sync_status=GraphSyncStatus.SYNCED).count(),
            "leads_pending_or_failed": Lead.objects.filter(organization=org)
            .exclude(graph_sync_status=GraphSyncStatus.SYNCED)
            .count(),
            "companies_synced": Company.objects.filter(organization=org, graph_sync_status=GraphSyncStatus.SYNCED).count(),
        }
        return Response({**payload["stats"], "sync_health": sync_counts})


class GraphSyncRetryView(OrganizationScopedMixin, APIView):
    permission_classes = [IsOrgAnalystOrAdmin]

    def post(self, request):
        org = self.get_organization()
        leads = list(Lead.objects.filter(organization=org).exclude(graph_sync_status=GraphSyncStatus.SYNCED))
        rels = list(
            ExtractedRelationship.objects.select_related("source_entity", "target_entity")
            .filter(organization=org)
            .exclude(graph_sync_status=GraphSyncStatus.SYNCED)
        )
        res = Neo4jGraphService().sync_organization_records(org, leads, rels)
        code = status.HTTP_200_OK if res.get("synced") else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(res, status=code)


class GraphExplainView(OrganizationScopedMixin, APIView):
    def post(self, request):
        org = self.get_organization()
        node_id = (request.data.get("node_id") or "").strip()
        if not node_id:
            return Response({"detail": "node_id is required."}, status=status.HTTP_400_BAD_REQUEST)

        rels = ExtractedRelationship.objects.select_related(
            "source_entity", "target_entity", "source_file"
        ).filter(organization=org).filter(
            Q(source_entity_id=node_id) | Q(target_entity_id=node_id)
        )[:25]

        evidence_items = [
            {
                "statement": f"{r.source_entity.raw_value} --[{r.relationship_type}]--> {r.target_entity.raw_value}",
                "confidence": r.confidence_score,
                "source_file": r.source_file.original_filename if r.source_file else "",
                "source_snippet": r.source_snippet,
                "extraction_method": r.extraction_method,
            }
            for r in rels
        ]
        summary = (
            f"Found {len(evidence_items)} verified graph connection(s) grounded in uploaded source documents."
            if evidence_items
            else "No graph relationships found for the selected node in this organization."
        )
        return Response({"node_id": node_id, "summary": summary, "evidence": evidence_items})
