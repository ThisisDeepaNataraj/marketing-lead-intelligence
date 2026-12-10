from unittest.mock import MagicMock, patch
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APIClient
from apps.accounts.models import Organization, OrganizationMembership, User
from apps.extraction.hybrid_extractor import extract_leads_hybrid
from apps.extraction.models import ExtractedEntity, ExtractedRelationship
from apps.ingestion.models import ProcessingJob, UploadedFile
from apps.ingestion.parsers import ParsedDocument
from apps.leads.cleaning import (
    normalize_company_name,
    normalize_email_address,
    normalize_phone_number,
    standardize_location,
)
from apps.leads.models import DuplicateCandidate, GraphSyncStatus, Lead


def test_canonical_prose_extraction():
    doc = ParsedDocument(
        file_type="TEXT",
        text_blocks=[
            "John works at ABC Technologies in Chennai. He is interested in CRM software and discovered our company through LinkedIn."
        ],
        extraction_method="TEXT",
    )
    results = extract_leads_hybrid(doc)
    assert len(results) == 1
    lead = results[0]
    assert lead.full_name == "John"
    assert lead.company_name == "ABC Technologies"
    assert lead.location == "Chennai"
    assert any("crm software" in p.lower() for p in lead.products_or_services)
    assert lead.marketing_source == "LinkedIn"


def test_cleaning_and_normalization_helpers():
    assert normalize_company_name("ABC Technologies Pvt. Ltd.") == "abc technologies"
    assert normalize_company_name("Northstar Cloud Inc.") == "northstar cloud"
    assert standardize_location("bangalore") == ("Bengaluru", "bengaluru")
    assert standardize_location("Madras") == ("Chennai", "chennai")

    email, ok = normalize_email_address("  PRIYA.NAIR@Example.COM ")
    assert ok is True and email == "priya.nair@example.com"
    bad_email, bad_ok = normalize_email_address("not-an-email")
    assert bad_ok is False

    phone, phone_ok = normalize_phone_number("+91 98400 12345", default_region="IN")
    assert phone_ok is True and phone == "+919840012345"


@pytest.mark.django_db
def test_full_pipeline_entity_relationship_dedup_and_neo4j_sync(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    settings.CELERY_TASK_ALWAYS_EAGER = True

    user = User.objects.create_user(email="analyst@org.example", password="Password123!", full_name="Analyst")
    org = Organization.objects.create(name="Test Org")
    OrganizationMembership.objects.create(organization=org, user=user, role="ANALYST", is_default=True)

    client = APIClient()
    client.force_authenticate(user=user)

    # 1. Mock Neo4j driver so we verify exact Cypher MERGE invocation & SYNCED status
    mock_session = MagicMock()
    mock_driver = MagicMock()
    mock_driver.session.return_value.__enter__.return_value = mock_session

    with patch("apps.graph.neo4j_service.GraphDatabase.driver", return_value=mock_driver):
        settings.NEO4J_PASSWORD = "test-password"
        res = client.post(
            reverse("upload-list-create"),
            {
                "pasted_text": (
                    "John works at ABC Technologies in Chennai. "
                    "He is interested in CRM software and discovered our company through LinkedIn.\n\n"
                    "John works at Beta Systems in Mumbai."
                ),
                "title": "field_notes",
                "auto_process": "true",
            },
            format="json",
        )
        assert res.status_code == 201
        assert mock_session.run.called

    # Verify entities & relationships created in PostgreSQL
    assert ExtractedEntity.objects.filter(organization=org, entity_type="PERSON", raw_value="John").exists()
    assert ExtractedEntity.objects.filter(organization=org, entity_type="ORGANIZATION", raw_value="ABC Technologies").exists()
    assert ExtractedEntity.objects.filter(organization=org, entity_type="LOCATION", raw_value="Chennai").exists()
    assert ExtractedEntity.objects.filter(organization=org, entity_type="PRODUCT").exists()
    assert ExtractedEntity.objects.filter(organization=org, entity_type="MARKETING_SOURCE", raw_value="LinkedIn").exists()

    rels = set(
        ExtractedRelationship.objects.filter(organization=org).values_list("relationship_type", flat=True)
    )
    assert {"WORKS_AT", "LOCATED_IN", "INTERESTED_IN", "ACQUIRED_THROUGH"}.issubset(rels)

    # Verify two "John" records without matching email/phone were NOT auto-merged -> PENDING DuplicateCandidate
    leads = Lead.objects.filter(organization=org)
    assert leads.count() == 2
    assert leads.filter(is_duplicate=True).count() == 0
    pending_dup = DuplicateCandidate.objects.filter(organization=org, status=DuplicateCandidate.Status.PENDING).first()
    assert pending_dup is not None

    # Verify SYNCED graph status when Neo4j succeeded
    assert leads.filter(graph_sync_status=GraphSyncStatus.SYNCED).count() == 2

    # Reviewer can dismiss the uncertain duplicate match (distinct individuals named John)
    dismiss_res = client.post(
        reverse("duplicate-resolve", kwargs={"duplicate_id": str(pending_dup.id)}),
        {"action": "DISMISS"},
        format="json",
    )
    assert dismiss_res.status_code == 200
    assert dismiss_res.json()["status"] == "DISMISSED"

    # Exact email duplicate via CSV DOES get marked DUPLICATE automatically
    csv_file = SimpleUploadedFile(
        "exact_dup.csv",
        b"Name,Email,Company,Location\nPriya Nair,priya@cloud.example,CloudScale,Chennai\nPriya N,priya@cloud.example,CloudScale,Chennai\n",
        content_type="text/csv",
    )
    settings.NEO4J_PASSWORD = ""  # Test offline Neo4j graceful failure tracking
    dup_res = client.post(reverse("upload-list-create"), {"files": [csv_file], "auto_process": "true"})
    assert dup_res.status_code == 201
    priya_dups = Lead.objects.filter(organization=org, email="priya@cloud.example", is_duplicate=True)
    assert priya_dups.count() == 1
    assert ProcessingJob.objects.filter(organization=org).count() == 2
