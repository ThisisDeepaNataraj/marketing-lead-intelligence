from datetime import datetime
from django.db import transaction
from apps.extraction.entity_relations import persist_entities_and_relationships
from apps.extraction.hybrid_extractor import extract_leads_hybrid
from apps.extraction.models import ExtractedRelationship
from apps.graph.neo4j_service import Neo4jGraphService
from apps.ingestion.models import ProcessingJob, ProcessingLog
from apps.ingestion.parsers import parse_document
from apps.ingestion.tasks import append_job_log
from apps.leads.cleaning import (
    evaluate_and_record_duplicates,
    normalize_company_name,
    normalize_email_address,
    normalize_person_name,
    normalize_phone_number,
    standardize_location,
)
from apps.leads.models import Campaign, Company, Lead, LeadInterest, MarketingSource


def _parse_optional_date(raw_date: str | None):
    if not raw_date:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(raw_date.strip(), fmt).date()
        except ValueError:
            continue
    return None


def run_full_extraction_pipeline(job: ProcessingJob) -> dict:
    org = job.organization
    uploaded = job.uploaded_file

    # Stage 1: Parse document
    append_job_log(job, "PARSING", f"Parsing {uploaded.original_filename} ({uploaded.file_type}).")
    parsed = parse_document(uploaded.storage_path, uploaded.file_type)
    for w in parsed.warnings:
        append_job_log(job, "PARSING", w, level=ProcessingLog.Level.WARNING)

    if parsed.preview_text and not uploaded.raw_text_preview:
        uploaded.raw_text_preview = parsed.preview_text
        uploaded.save(update_fields=["raw_text_preview"])

    job.progress_pct = 25
    job.save(update_fields=["progress_pct"])

    # Stage 2: Hybrid AI/NLP Extraction
    extracted_schemas = extract_leads_hybrid(parsed)
    append_job_log(
        job,
        "EXTRACTION",
        f"Extracted {len(extracted_schemas)} structured lead candidate(s) using {parsed.extraction_method}.",
    )
    job.progress_pct = 50
    job.save(update_fields=["progress_pct"])

    created_leads: list[Lead] = []
    all_entities_count = 0
    all_relationships: list[ExtractedRelationship] = []
    duplicates_count = 0

    # Stage 3 & 4: Clean, Normalize, Persist to PostgreSQL, Extract Entities & Relationships
    with transaction.atomic():
        for schema in extracted_schemas:
            norm_email, email_ok = normalize_email_address(schema.email)
            norm_phone, phone_ok = normalize_phone_number(schema.phone)
            canon_loc, norm_loc = standardize_location(schema.location)

            company_obj = None
            if schema.company_name.strip():
                comp_norm = normalize_company_name(schema.company_name) or schema.company_name.strip().lower()
                company_obj, _ = Company.objects.get_or_create(
                    organization=org,
                    normalized_name=comp_norm,
                    defaults={
                        "name": schema.company_name.strip(),
                        "industry": schema.industry.strip(),
                        "location": canon_loc,
                    },
                )
                if schema.industry and not company_obj.industry:
                    company_obj.industry = schema.industry.strip()
                    company_obj.save(update_fields=["industry"])

            source_obj = None
            if schema.marketing_source.strip():
                src_norm = schema.marketing_source.strip().lower()
                source_obj, _ = MarketingSource.objects.get_or_create(
                    organization=org,
                    normalized_name=src_norm,
                    defaults={"name": schema.marketing_source.strip()},
                )

            campaign_obj = None
            if schema.campaign_name.strip():
                camp_norm = schema.campaign_name.strip().lower()
                campaign_obj, _ = Campaign.objects.get_or_create(
                    organization=org,
                    normalized_name=camp_norm,
                    defaults={
                        "name": schema.campaign_name.strip(),
                        "channel": schema.marketing_source.strip(),
                    },
                )

            conf_values = list(schema.field_confidence.values()) or [0.8]
            avg_conf = round(sum(conf_values) / len(conf_values), 3)
            needs_review = avg_conf < 0.70 or not email_ok or not phone_ok or schema.full_name == "Unknown Contact"

            lead = Lead.objects.create(
                organization=org,
                company=company_obj,
                marketing_source=source_obj,
                campaign=campaign_obj,
                source_file=uploaded,
                full_name=schema.full_name.strip() or "Unknown Contact",
                normalized_name=normalize_person_name(schema.full_name) or "unknown contact",
                email=norm_email if email_ok else "",
                phone=schema.phone.strip(),
                normalized_phone=norm_phone,
                job_title=schema.job_title.strip(),
                location=canon_loc,
                normalized_location=norm_loc,
                industry=schema.industry.strip(),
                lead_status=schema.lead_status,
                conversion_stage=schema.conversion_stage.strip(),
                interaction_date=_parse_optional_date(schema.interaction_date),
                requirements_summary=schema.requirements_summary.strip(),
                source_snippet=schema.source_snippet[:500],
                extraction_method=schema.extraction_method,
                confidence_score=avg_conf,
                needs_review=needs_review,
                field_confidence_json=schema.field_confidence,
            )

            for prod in schema.products_or_services:
                p_clean = prod.strip()
                if p_clean:
                    LeadInterest.objects.get_or_create(
                        organization=org,
                        lead=lead,
                        normalized_product=p_clean.lower(),
                        defaults={
                            "product_or_service": p_clean,
                            "source_snippet": schema.source_snippet[:300],
                            "confidence_score": avg_conf,
                        },
                    )

            dup = evaluate_and_record_duplicates(org, lead)
            if dup is not None:
                duplicates_count += 1

            entities, rels = persist_entities_and_relationships(org, uploaded, lead, schema)
            all_entities_count += len(entities)
            all_relationships.extend(rels)
            created_leads.append(lead)

    job.records_extracted = len(created_leads)
    job.entities_created = all_entities_count
    job.relationships_created = len(all_relationships)
    job.duplicates_found = duplicates_count
    job.progress_pct = 80
    job.save(
        update_fields=[
            "records_extracted",
            "entities_created",
            "relationships_created",
            "duplicates_found",
            "progress_pct",
        ]
    )

    append_job_log(
        job,
        "CLEANING",
        f"Persisted {len(created_leads)} lead(s), {len(all_relationships)} relationship(s), {duplicates_count} duplicate candidate(s).",
    )

    # Stage 5: Neo4j Knowledge Graph Sync
    graph_result = Neo4jGraphService().sync_organization_records(
        org, created_leads, all_relationships
    )
    warnings = list(parsed.warnings)
    if graph_result.get("synced"):
        append_job_log(
            job,
            "GRAPH_SYNC",
            f"Synced {graph_result.get('edges_synced', 0)} relationship(s) to Neo4j.",
        )
    else:
        warn_msg = f"Neo4j sync deferred ({graph_result.get('error', 'unavailable')}); PostgreSQL records preserved and retryable."
        warnings.append(warn_msg)
        append_job_log(job, "GRAPH_SYNC", warn_msg, level=ProcessingLog.Level.WARNING)

    return {
        "records_extracted": len(created_leads),
        "entities_created": all_entities_count,
        "relationships_created": len(all_relationships),
        "duplicates_found": duplicates_count,
        "graph_synced": bool(graph_result.get("synced")),
        "warnings": warnings,
    }
