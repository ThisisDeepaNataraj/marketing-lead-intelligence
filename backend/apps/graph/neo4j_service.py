import logging
from typing import Any
from django.conf import settings
from neo4j import GraphDatabase
from apps.accounts.models import Organization
from apps.extraction.models import ExtractedEntity, ExtractedRelationship
from apps.leads.models import Company, GraphSyncStatus, Lead

logger = logging.getLogger(__name__)

ENTITY_TO_NODE_LABEL = {
    ExtractedEntity.EntityType.PERSON: "Person",
    ExtractedEntity.EntityType.ORGANIZATION: "Company",
    ExtractedEntity.EntityType.LOCATION: "Location",
    ExtractedEntity.EntityType.PRODUCT: "Product",
    ExtractedEntity.EntityType.INDUSTRY: "Industry",
    ExtractedEntity.EntityType.CAMPAIGN: "Campaign",
    ExtractedEntity.EntityType.MARKETING_SOURCE: "MarketingSource",
}

ALLOWED_RELATIONSHIP_TYPES = {
    "WORKS_AT",
    "LOCATED_IN",
    "INTERESTED_IN",
    "ACQUIRED_THROUGH",
    "BELONGS_TO",
    "GENERATED_BY",
    "RESPONDED_TO",
    "ASSOCIATED_WITH",
}


class Neo4jGraphService:
    """Manages Neo4j connectivity, schema constraints, idempotent sync, and tenant-scoped graph queries."""

    def __init__(self):
        self.uri = getattr(settings, "NEO4J_URI", "")
        self.user = getattr(settings, "NEO4J_USER", "neo4j")
        self.password = getattr(settings, "NEO4J_PASSWORD", "")
        self.database = getattr(settings, "NEO4J_DATABASE", "neo4j")

    def _get_driver(self):
        if not self.uri or not self.password:
            return None
        return GraphDatabase.driver(self.uri, auth=(self.user, self.password), connection_timeout=3.0)

    def ensure_constraints(self, session) -> None:
        for label in ENTITY_TO_NODE_LABEL.values():
            session.run(
                f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) "
                f"REQUIRE (n.organization_id, n.canonical_key) IS NODE KEY"
            )

    def sync_organization_records(
        self,
        organization: Organization,
        leads: list[Lead],
        relationships: list[ExtractedRelationship],
    ) -> dict[str, Any]:
        """Idempotently upsert graph nodes & edges in Neo4j. Marks PG sync status accurately."""
        org_id = str(organization.id)
        driver = None
        try:
            driver = self._get_driver()
            if driver is None:
                raise RuntimeError("Neo4j credentials not configured.")
            driver.verify_connectivity()

            with driver.session(database=self.database) as session:
                try:
                    self.ensure_constraints(session)
                except Exception:
                    # Community edition fallback: separate index creation
                    for label in ENTITY_TO_NODE_LABEL.values():
                        session.run(f"CREATE INDEX IF NOT EXISTS FOR (n:{label}) ON (n.organization_id, n.canonical_key)")

                synced_nodes = 0
                synced_edges = 0

                for rel in relationships:
                    src_label = ENTITY_TO_NODE_LABEL.get(rel.source_entity.entity_type)
                    tgt_label = ENTITY_TO_NODE_LABEL.get(rel.target_entity.entity_type)
                    rel_type = rel.relationship_type
                    if not src_label or not tgt_label or rel_type not in ALLOWED_RELATIONSHIP_TYPES:
                        continue

                    src_key = f"{rel.source_entity.entity_type}:{rel.source_entity.normalized_value}"
                    tgt_key = f"{rel.target_entity.entity_type}:{rel.target_entity.normalized_value}"

                    cypher = (
                        f"MERGE (a:{src_label} {{organization_id: $org_id, canonical_key: $src_key}}) "
                        f"ON CREATE SET a.name = $src_name, a.pg_id = $src_pg_id, a.entity_type = $src_type "
                        f"SET a.name = $src_name "
                        f"MERGE (b:{tgt_label} {{organization_id: $org_id, canonical_key: $tgt_key}}) "
                        f"ON CREATE SET b.name = $tgt_name, b.pg_id = $tgt_pg_id, b.entity_type = $tgt_type "
                        f"SET b.name = $tgt_name "
                        f"MERGE (a)-[r:{rel_type} {{organization_id: $org_id, pg_relationship_id: $rel_id}}]->(b) "
                        f"SET r.confidence = $confidence, r.snippet = $snippet, r.extraction_method = $method, r.source_file_id = $file_id"
                    )
                    session.run(
                        cypher,
                        org_id=org_id,
                        src_key=src_key,
                        src_name=rel.source_entity.raw_value,
                        src_pg_id=str(rel.source_entity.linked_record_id or rel.source_entity.id),
                        src_type=rel.source_entity.entity_type,
                        tgt_key=tgt_key,
                        tgt_name=rel.target_entity.raw_value,
                        tgt_pg_id=str(rel.target_entity.linked_record_id or rel.target_entity.id),
                        tgt_type=rel.target_entity.entity_type,
                        rel_id=str(rel.id),
                        confidence=float(rel.confidence_score),
                        snippet=rel.source_snippet[:400],
                        method=rel.extraction_method,
                        file_id=str(rel.source_file_id),
                    )
                    synced_nodes += 2
                    synced_edges += 1

                    rel.graph_sync_status = GraphSyncStatus.SYNCED
                    rel.save(update_fields=["graph_sync_status"])

                for lead in leads:
                    lead.graph_sync_status = GraphSyncStatus.SYNCED
                    lead.save(update_fields=["graph_sync_status"])
                    if lead.company:
                        lead.company.graph_sync_status = GraphSyncStatus.SYNCED
                        lead.company.save(update_fields=["graph_sync_status"])

                return {"synced": True, "backend": "neo4j", "nodes_touched": synced_nodes, "edges_synced": synced_edges}
        except Exception as exc:
            logger.warning("Neo4j sync deferred/failed for org %s: %s", org_id, exc)
            Lead.objects.filter(id__in=[l.id for l in leads]).update(graph_sync_status=GraphSyncStatus.FAILED)
            Company.objects.filter(id__in=[l.company_id for l in leads if l.company_id]).update(
                graph_sync_status=GraphSyncStatus.FAILED
            )
            ExtractedRelationship.objects.filter(id__in=[r.id for r in relationships]).update(
                graph_sync_status=GraphSyncStatus.FAILED
            )
            return {"synced": False, "backend": "neo4j", "error": str(exc)}
        finally:
            if driver is not None:
                driver.close()

    def query_graph(
        self,
        organization: Organization,
        entity_types: list[str] | None = None,
        search: str = "",
        limit: int = 120,
    ) -> dict[str, Any]:
        """Query Neo4j for org-scoped subgraph; falls back to PostgreSQL ExtractedRelationship projection if Neo4j is offline."""
        org_id = str(organization.id)
        driver = None
        try:
            driver = self._get_driver()
            if driver is not None:
                driver.verify_connectivity()
                with driver.session(database=self.database) as session:
                    result = session.run(
                        """
                        MATCH (a {organization_id: $org_id})-[r]->(b {organization_id: $org_id})
                        WHERE ($search = '' OR toLower(a.name) CONTAINS toLower($search) OR toLower(b.name) CONTAINS toLower($search))
                        RETURN a, r, b, type(r) AS rel_type, labels(a)[0] AS a_label, labels(b)[0] AS b_label
                        LIMIT $limit
                        """,
                        org_id=org_id,
                        search=search.strip(),
                        limit=limit,
                    )
                    nodes_map: dict[str, dict] = {}
                    edges: list[dict] = []
                    for row in result:
                        a = row["a"]
                        b = row["b"]
                        r = row["r"]
                        a_type = a.get("entity_type") or row["a_label"].upper()
                        b_type = b.get("entity_type") or row["b_label"].upper()
                        if entity_types and (a_type not in entity_types and b_type not in entity_types):
                            continue
                        a_id = a.get("canonical_key")
                        b_id = b.get("canonical_key")
                        nodes_map[a_id] = {
                            "id": a_id,
                            "label": a.get("name"),
                            "entity_type": a_type,
                            "pg_id": a.get("pg_id"),
                            "properties": dict(a),
                        }
                        nodes_map[b_id] = {
                            "id": b_id,
                            "label": b.get("name"),
                            "entity_type": b_type,
                            "pg_id": b.get("pg_id"),
                            "properties": dict(b),
                        }
                        edges.append(
                            {
                                "id": r.get("pg_relationship_id") or f"{a_id}-{row['rel_type']}-{b_id}",
                                "source": a_id,
                                "target": b_id,
                                "label": row["rel_type"],
                                "confidence": r.get("confidence", 0.8),
                                "snippet": r.get("snippet", ""),
                                "extraction_method": r.get("extraction_method", "HYBRID"),
                            }
                        )
                    return self._format_payload(list(nodes_map.values()), edges, backend="neo4j")
        except Exception as exc:
            logger.info("Neo4j query unavailable (%s); serving PostgreSQL graph projection.", exc)
        finally:
            if driver is not None:
                driver.close()

        return self._query_postgres_projection(organization, entity_types, search, limit)

    def _query_postgres_projection(
        self,
        organization: Organization,
        entity_types: list[str] | None,
        search: str,
        limit: int,
    ) -> dict[str, Any]:
        qs = (
            ExtractedRelationship.objects.select_related("source_entity", "target_entity", "source_file")
            .filter(organization=organization)
        )
        if entity_types:
            qs = qs.filter(source_entity__entity_type__in=entity_types) | qs.filter(
                target_entity__entity_type__in=entity_types
            )
        if search.strip():
            s = search.strip()
            qs = qs.filter(source_entity__raw_value__icontains=s) | qs.filter(
                target_entity__raw_value__icontains=s
            )
            qs = qs.filter(organization=organization)

        rels = list(qs.distinct()[:limit])
        nodes_map: dict[str, dict] = {}
        edges: list[dict] = []
        for rel in rels:
            for ent in (rel.source_entity, rel.target_entity):
                if ent.entity_type not in ENTITY_TO_NODE_LABEL:
                    continue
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
            if str(rel.source_entity.id) in nodes_map and str(rel.target_entity.id) in nodes_map:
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
        return self._format_payload(list(nodes_map.values()), edges, backend="postgres_fallback")

    @staticmethod
    def _format_payload(nodes: list[dict], edges: list[dict], backend: str) -> dict[str, Any]:
        by_label: dict[str, int] = {}
        for n in nodes:
            t = n["entity_type"]
            by_label[t] = by_label.get(t, 0) + 1
        by_rel: dict[str, int] = {}
        for e in edges:
            l = e["label"]
            by_rel[l] = by_rel.get(l, 0) + 1
        return {
            "nodes": nodes,
            "edges": edges,
            "stats": {
                "node_count": len(nodes),
                "edge_count": len(edges),
                "by_label": by_label,
                "by_relationship": by_rel,
                "backend": backend,
            },
        }
