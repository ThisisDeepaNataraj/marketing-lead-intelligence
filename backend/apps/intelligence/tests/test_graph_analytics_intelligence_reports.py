from datetime import date
import pytest
from django.urls import reverse
from rest_framework.test import APIClient
from apps.accounts.models import Organization, OrganizationMembership, User
from apps.extraction.models import ExtractedEntity, ExtractedRelationship
from apps.ingestion.models import UploadedFile
from apps.leads.models import Campaign, Company, Lead, LeadInterest, MarketingSource


def _seed_org_data():
    user = User.objects.create_user(email="lead@intel.example", password="Password123!", full_name="Lead Admin")
    other_user = User.objects.create_user(email="other@rival.example", password="Password123!", full_name="Rival")
    org = Organization.objects.create(name="Intel Org")
    rival_org = Organization.objects.create(name="Rival Org")
    OrganizationMembership.objects.create(organization=org, user=user, role="ADMIN", is_default=True)
    OrganizationMembership.objects.create(organization=rival_org, user=other_user, role="ADMIN", is_default=True)

    f = UploadedFile.objects.create(
        organization=org,
        uploaded_by=user,
        original_filename="seed.txt",
        storage_path="/tmp/seed.txt",
        file_type="TEXT",
        file_size_bytes=120,
        sha256_hash="a" * 64,
        status="PROCESSED",
    )
    comp = Company.objects.create(
        organization=org, name="ABC Technologies", normalized_name="abc technologies", industry="SaaS", location="Chennai"
    )
    src = MarketingSource.objects.create(organization=org, name="LinkedIn", normalized_name="linkedin")
    camp = Campaign.objects.create(organization=org, name="Q1 Cloud Launch", normalized_name="q1 cloud launch", channel="LinkedIn")

    lead1 = Lead.objects.create(
        organization=org,
        company=comp,
        marketing_source=src,
        campaign=camp,
        source_file=f,
        full_name="John",
        normalized_name="john",
        email="john@abctech.example",
        location="Chennai",
        normalized_location="chennai",
        industry="SaaS",
        lead_status=Lead.LeadStatus.QUALIFIED,
        interaction_date=date(2026, 2, 15),
        source_snippet="John works at ABC Technologies in Chennai.",
    )
    LeadInterest.objects.create(
        organization=org, lead=lead1, product_or_service="CRM Software", normalized_product="crm software"
    )

    e_person = ExtractedEntity.objects.create(
        organization=org, source_file=f, entity_type="PERSON", raw_value="John", normalized_value="john", linked_record_id=lead1.id
    )
    e_comp = ExtractedEntity.objects.create(
        organization=org, source_file=f, entity_type="ORGANIZATION", raw_value="ABC Technologies", normalized_value="abc technologies", linked_record_id=comp.id
    )
    e_prod = ExtractedEntity.objects.create(
        organization=org, source_file=f, entity_type="PRODUCT", raw_value="CRM Software", normalized_value="crm software"
    )
    ExtractedRelationship.objects.create(
        organization=org, source_file=f, source_entity=e_person, relationship_type="WORKS_AT", target_entity=e_comp, source_snippet="John works at ABC Technologies"
    )
    ExtractedRelationship.objects.create(
        organization=org, source_file=f, source_entity=e_person, relationship_type="INTERESTED_IN", target_entity=e_prod, source_snippet="interested in CRM Software"
    )

    return user, other_user, org, rival_org, lead1, e_person


@pytest.mark.django_db
def test_graph_apis_and_isolation():
    user, other_user, org, _, _, e_person = _seed_org_data()
    client = APIClient()
    client.force_authenticate(user=user)

    graph_res = client.get(reverse("graph-explore"))
    assert graph_res.status_code == 200
    payload = graph_res.json()
    assert payload["stats"]["node_count"] == 3
    assert payload["stats"]["edge_count"] == 2

    expand_res = client.get(reverse("graph-node-expand", kwargs={"node_id": str(e_person.id)}))
    assert expand_res.status_code == 200
    assert expand_res.json()["stats"]["edge_count"] == 2

    explain_res = client.post(reverse("graph-explain"), {"node_id": str(e_person.id)}, format="json")
    assert explain_res.status_code == 200
    assert len(explain_res.json()["evidence"]) == 2

    # Rival org sees 0 nodes
    client.force_authenticate(user=other_user)
    rival_res = client.get(reverse("graph-explore"))
    assert rival_res.status_code == 200
    assert rival_res.json()["stats"]["node_count"] == 0


@pytest.mark.django_db
def test_analytics_kpis_distributions_trends_and_conditional_funnel():
    user, _, _, _, lead1, _ = _seed_org_data()
    client = APIClient()
    client.force_authenticate(user=user)

    kpi_res = client.get(reverse("analytics-kpis"))
    assert kpi_res.status_code == 200
    assert kpi_res.json()["total_leads"] == 1
    assert kpi_res.json()["qualified_leads"] == 1
    assert kpi_res.json()["unique_companies"] == 1

    dist_res = client.get(reverse("analytics-distributions"))
    assert dist_res.status_code == 200
    assert dist_res.json()["by_location"][0]["name"] == "Chennai"
    assert dist_res.json()["by_source"][0]["name"] == "LinkedIn"

    trends_res = client.get(reverse("analytics-trends"))
    assert trends_res.status_code == 200
    assert trends_res.json()["monthly_trends"][0]["month"] == "2026-02"

    # Funnel should NOT be shown when conversion_stage is absent
    funnel_res = client.get(reverse("analytics-funnel"))
    assert funnel_res.status_code == 200
    assert funnel_res.json()["available"] is False

    # When conversion_stage exists, funnel becomes available
    lead1.conversion_stage = "Demo Scheduled"
    lead1.save(update_fields=["conversion_stage"])
    funnel_after = client.get(reverse("analytics-funnel"))
    assert funnel_after.json()["available"] is True
    assert funnel_after.json()["stages"][0]["stage"] == "Demo Scheduled"


@pytest.mark.django_db
def test_nl_search_ai_insights_and_exports():
    user, _, _, _, _, _ = _seed_org_data()
    client = APIClient()
    client.force_authenticate(user=user)

    # NL Search 1
    r1 = client.post(
        reverse("nl-search"),
        {"query": "Show all leads from Chennai interested in CRM software."},
        format="json",
    )
    assert r1.status_code == 200
    assert r1.json()["total_count"] == 1
    assert r1.json()["results"][0]["full_name"] == "John"

    # NL Search 2
    r2 = client.post(
        reverse("nl-search"),
        {"query": "Find companies connected to LinkedIn leads."},
        format="json",
    )
    assert r2.status_code == 200
    assert r2.json()["target"] == "companies"
    assert r2.json()["results"][0]["name"] == "ABC Technologies"

    # NL Search 3
    r3 = client.post(
        reverse("nl-search"),
        {"query": "Show all people working at ABC Technologies."},
        format="json",
    )
    assert r3.status_code == 200
    assert r3.json()["results"][0]["company_name"] == "ABC Technologies"

    # AI Insights
    ins_res = client.post(reverse("ai-insights"), {}, format="json")
    assert ins_res.status_code == 200
    assert ins_res.json()["observed_summary"]["total_leads"] == 1
    assert any("LinkedIn" in i["title"] for i in ins_res.json()["insights"])

    # Exports: CSV, XLSX, PDF
    csv_res = client.get(reverse("reports-leads-export") + "?export_format=csv")
    assert csv_res.status_code == 200
    assert b"ABC Technologies" in csv_res.content

    xlsx_res = client.get(reverse("reports-leads-export") + "?export_format=xlsx")
    assert xlsx_res.status_code == 200
    assert xlsx_res.content.startswith(b"PK\x03\x04")

    pdf_res = client.get(reverse("reports-leads-export") + "?export_format=pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")

    summary_pdf = client.get(reverse("reports-analytics-export") + "?export_format=pdf")
    assert summary_pdf.status_code == 200
    assert summary_pdf.content.startswith(b"%PDF")
