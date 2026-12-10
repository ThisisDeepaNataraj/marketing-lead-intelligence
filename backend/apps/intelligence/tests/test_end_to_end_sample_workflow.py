import pytest
from django.conf import settings as django_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APIClient
from apps.accounts.models import Organization, OrganizationMembership, User
from apps.leads.models import DuplicateCandidate, Lead

SAMPLE_DIR = django_settings.PROJECT_ROOT / "sample_data"


@pytest.mark.django_db
def test_complete_end_to_end_workflow_with_sample_datasets(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    settings.CELERY_TASK_ALWAYS_EAGER = True

    user = User.objects.create_user(email="e2e@northstar.example", password="Password123!", full_name="E2E Lead")
    org = Organization.objects.create(name="Northstar E2E")
    OrganizationMembership.objects.create(organization=org, user=user, role="ADMIN", is_default=True)

    client = APIClient()
    client.force_authenticate(user=user)

    files = []
    for fname, ctype in [
        ("leads_enterprise_q1.csv", "text/csv"),
        ("event_attendees_apac.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("partner_brief_chennai.pdf", "application/pdf"),
        ("webinar_notes_crm.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ]:
        fpath = SAMPLE_DIR / fname
        assert fpath.exists(), f"Missing sample file {fpath}"
        files.append(SimpleUploadedFile(fname, fpath.read_bytes(), content_type=ctype))

    # 1. Upload & process all 4 formats together
    up_res = client.post(reverse("upload-list-create"), {"files": files, "auto_process": "true"})
    assert up_res.status_code == 201
    assert len(up_res.json()) == 4

    # 2. Verify Leads, Duplicate Review Queue, and Cross-Doc Consolidation
    assert Lead.objects.filter(organization=org).count() >= 10
    assert Lead.objects.filter(organization=org, is_duplicate=True).count() >= 1
    assert DuplicateCandidate.objects.filter(
        organization=org, status=DuplicateCandidate.Status.PENDING
    ).exists()

    # 3. Verify Knowledge Graph API
    g_res = client.get(reverse("graph-explore"))
    assert g_res.status_code == 200
    assert g_res.json()["stats"]["node_count"] >= 8
    assert g_res.json()["stats"]["edge_count"] >= 10

    # 4. Verify Analytics & Funnel (sample CSV/XLSX have conversion_stage values)
    k_res = client.get(reverse("analytics-kpis"))
    assert k_res.status_code == 200
    assert k_res.json()["total_leads"] >= 9
    assert k_res.json()["unique_companies"] >= 5

    f_res = client.get(reverse("analytics-funnel"))
    assert f_res.status_code == 200
    assert f_res.json()["available"] is True

    # 5. Verify NL Search & AI Insights
    nl_res = client.post(
        reverse("nl-search"),
        {"query": "Show all leads from Chennai interested in CRM software."},
        format="json",
    )
    assert nl_res.status_code == 200
    assert nl_res.json()["total_count"] >= 2

    ins_res = client.post(reverse("ai-insights"), {}, format="json")
    assert ins_res.status_code == 200
    assert len(ins_res.json()["insights"]) >= 3

    # 6. Verify Export
    exp_res = client.get(reverse("reports-leads-export") + "?export_format=csv")
    assert exp_res.status_code == 200
    assert b"ABC Technologies" in exp_res.content
