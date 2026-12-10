from apps.accounts.models import Organization
from apps.extraction.models import ExtractedEntity, ExtractedRelationship
from apps.extraction.schemas import ExtractedLeadSchema
from apps.ingestion.models import UploadedFile
from apps.leads.cleaning import normalize_company_name, normalize_person_name, standardize_location
from apps.leads.models import Lead


def _upsert_entity(
    organization: Organization,
    source_file: UploadedFile,
    entity_type: str,
    raw_value: str,
    normalized_value: str,
    source_snippet: str,
    confidence: float,
    extraction_method: str,
    linked_record_type: str = "",
    linked_record_id=None,
) -> ExtractedEntity:
    existing = ExtractedEntity.objects.filter(
        organization=organization,
        entity_type=entity_type,
        normalized_value=normalized_value,
    ).first()
    if existing:
        return existing

    return ExtractedEntity.objects.create(
        organization=organization,
        source_file=source_file,
        entity_type=entity_type,
        raw_value=raw_value[:500],
        normalized_value=normalized_value[:500],
        source_snippet=source_snippet[:500],
        confidence_score=confidence,
        extraction_method=extraction_method,
        needs_verification=confidence < 0.70,
        linked_record_type=linked_record_type,
        linked_record_id=linked_record_id,
    )


def _create_relationship(
    organization: Organization,
    source_file: UploadedFile,
    source_entity: ExtractedEntity,
    relationship_type: str,
    target_entity: ExtractedEntity,
    source_snippet: str,
    confidence: float,
    extraction_method: str,
) -> tuple[ExtractedRelationship, bool]:
    rel, created = ExtractedRelationship.objects.get_or_create(
        organization=organization,
        source_file=source_file,
        source_entity=source_entity,
        relationship_type=relationship_type,
        target_entity=target_entity,
        defaults={
            "source_snippet": source_snippet[:500],
            "confidence_score": confidence,
            "extraction_method": extraction_method,
        },
    )
    return rel, created


def persist_entities_and_relationships(
    organization: Organization,
    source_file: UploadedFile,
    lead: Lead,
    schema: ExtractedLeadSchema,
) -> tuple[list[ExtractedEntity], list[ExtractedRelationship]]:
    """Create evidence-backed entities and relationships grounded in the source lead."""
    entities: list[ExtractedEntity] = []
    relationships: list[ExtractedRelationship] = []
    snippet = schema.source_snippet or lead.source_snippet or ""
    method = schema.extraction_method or lead.extraction_method or "HYBRID"
    base_conf = float(lead.confidence_score or 0.8)

    person_ent = _upsert_entity(
        organization=organization,
        source_file=source_file,
        entity_type=ExtractedEntity.EntityType.PERSON,
        raw_value=lead.full_name,
        normalized_value=normalize_person_name(lead.full_name) or str(lead.id),
        source_snippet=snippet,
        confidence=schema.field_confidence.get("full_name", base_conf),
        extraction_method=method,
        linked_record_type="Lead",
        linked_record_id=lead.id,
    )
    entities.append(person_ent)

    company_ent = None
    if lead.company:
        company_ent = _upsert_entity(
            organization=organization,
            source_file=source_file,
            entity_type=ExtractedEntity.EntityType.ORGANIZATION,
            raw_value=lead.company.name,
            normalized_value=lead.company.normalized_name or normalize_company_name(lead.company.name),
            source_snippet=snippet,
            confidence=schema.field_confidence.get("company_name", base_conf),
            extraction_method=method,
            linked_record_type="Company",
            linked_record_id=lead.company.id,
        )
        entities.append(company_ent)
        rel, created = _create_relationship(
            organization,
            source_file,
            person_ent,
            ExtractedRelationship.RelationshipType.WORKS_AT,
            company_ent,
            snippet,
            base_conf,
            method,
        )
        if created:
            relationships.append(rel)

    if lead.location:
        canon_loc, norm_loc = standardize_location(lead.location)
        loc_ent = _upsert_entity(
            organization=organization,
            source_file=source_file,
            entity_type=ExtractedEntity.EntityType.LOCATION,
            raw_value=canon_loc,
            normalized_value=norm_loc,
            source_snippet=snippet,
            confidence=schema.field_confidence.get("location", base_conf),
            extraction_method=method,
        )
        entities.append(loc_ent)
        loc_owner = company_ent if company_ent is not None else person_ent
        rel, created = _create_relationship(
            organization,
            source_file,
            loc_owner,
            ExtractedRelationship.RelationshipType.LOCATED_IN,
            loc_ent,
            snippet,
            base_conf,
            method,
        )
        if created:
            relationships.append(rel)

    if lead.industry:
        ind_ent = _upsert_entity(
            organization=organization,
            source_file=source_file,
            entity_type=ExtractedEntity.EntityType.INDUSTRY,
            raw_value=lead.industry,
            normalized_value=lead.industry.strip().lower(),
            source_snippet=snippet,
            confidence=base_conf,
            extraction_method=method,
        )
        entities.append(ind_ent)
        ind_owner = company_ent if company_ent is not None else person_ent
        rel, created = _create_relationship(
            organization,
            source_file,
            ind_owner,
            ExtractedRelationship.RelationshipType.BELONGS_TO,
            ind_ent,
            snippet,
            base_conf,
            method,
        )
        if created:
            relationships.append(rel)

    if lead.job_title:
        title_ent = _upsert_entity(
            organization=organization,
            source_file=source_file,
            entity_type=ExtractedEntity.EntityType.JOB_TITLE,
            raw_value=lead.job_title,
            normalized_value=lead.job_title.strip().lower(),
            source_snippet=snippet,
            confidence=base_conf,
            extraction_method=method,
        )
        entities.append(title_ent)
        rel, created = _create_relationship(
            organization,
            source_file,
            person_ent,
            ExtractedRelationship.RelationshipType.ASSOCIATED_WITH,
            title_ent,
            snippet,
            base_conf,
            method,
        )
        if created:
            relationships.append(rel)

    for interest in lead.interests.all():
        prod_ent = _upsert_entity(
            organization=organization,
            source_file=source_file,
            entity_type=ExtractedEntity.EntityType.PRODUCT,
            raw_value=interest.product_or_service,
            normalized_value=interest.normalized_product,
            source_snippet=interest.source_snippet or snippet,
            confidence=interest.confidence_score,
            extraction_method=method,
        )
        entities.append(prod_ent)
        rel, created = _create_relationship(
            organization,
            source_file,
            person_ent,
            ExtractedRelationship.RelationshipType.INTERESTED_IN,
            prod_ent,
            interest.source_snippet or snippet,
            interest.confidence_score,
            method,
        )
        if created:
            relationships.append(rel)

    source_ent = None
    if lead.marketing_source:
        source_ent = _upsert_entity(
            organization=organization,
            source_file=source_file,
            entity_type=ExtractedEntity.EntityType.MARKETING_SOURCE,
            raw_value=lead.marketing_source.name,
            normalized_value=lead.marketing_source.normalized_name,
            source_snippet=snippet,
            confidence=base_conf,
            extraction_method=method,
            linked_record_type="MarketingSource",
            linked_record_id=lead.marketing_source.id,
        )
        entities.append(source_ent)
        rel, created = _create_relationship(
            organization,
            source_file,
            person_ent,
            ExtractedRelationship.RelationshipType.ACQUIRED_THROUGH,
            source_ent,
            snippet,
            base_conf,
            method,
        )
        if created:
            relationships.append(rel)

    if lead.campaign:
        camp_ent = _upsert_entity(
            organization=organization,
            source_file=source_file,
            entity_type=ExtractedEntity.EntityType.CAMPAIGN,
            raw_value=lead.campaign.name,
            normalized_value=lead.campaign.normalized_name,
            source_snippet=snippet,
            confidence=base_conf,
            extraction_method=method,
            linked_record_type="Campaign",
            linked_record_id=lead.campaign.id,
        )
        entities.append(camp_ent)
        rel, created = _create_relationship(
            organization,
            source_file,
            person_ent,
            ExtractedRelationship.RelationshipType.RESPONDED_TO,
            camp_ent,
            snippet,
            base_conf,
            method,
        )
        if created:
            relationships.append(rel)
        if source_ent is not None:
            assoc, created_assoc = _create_relationship(
                organization,
                source_file,
                camp_ent,
                ExtractedRelationship.RelationshipType.ASSOCIATED_WITH,
                source_ent,
                snippet,
                base_conf,
                method,
            )
            if created_assoc:
                relationships.append(assoc)

    return entities, relationships
