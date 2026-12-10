import io
import pandas as pd
import pymupdf
import pytest
from docx import Document
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APIClient
from apps.accounts.models import Organization, OrganizationMembership, User
from apps.ingestion.models import UploadedFile
from apps.ingestion.parsers import parse_document


def test_parse_csv_xlsx_pdf_docx_and_txt(tmp_path):
    # CSV
    csv_path = tmp_path / "leads.csv"
    csv_path.write_text("Name,Email,Company\nJohn Doe,john@acme.example,Acme Tech\n", encoding="utf-8")
    csv_doc = parse_document(csv_path, UploadedFile.FileType.CSV)
    assert len(csv_doc.records) == 1
    assert csv_doc.records[0]["Email"] == "john@acme.example"
    assert csv_doc.extraction_method == "PANDAS"

    # XLSX
    xlsx_path = tmp_path / "leads.xlsx"
    pd.DataFrame([{"Name": "Priya Nair", "Location": "Chennai"}]).to_excel(xlsx_path, index=False)
    xlsx_doc = parse_document(xlsx_path, UploadedFile.FileType.XLSX)
    assert len(xlsx_doc.records) == 1
    assert xlsx_doc.records[0]["Location"] == "Chennai"

    # PDF
    pdf_path = tmp_path / "brief.pdf"
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Ananya Rao at CloudScale India is interested in Analytics Suite.")
    pdf.save(pdf_path)
    pdf.close()
    pdf_doc = parse_document(pdf_path, UploadedFile.FileType.PDF)
    assert any("Ananya Rao" in blk for blk in pdf_doc.text_blocks)
    assert pdf_doc.extraction_method == "PYMUPDF"

    # DOCX
    docx_path = tmp_path / "notes.docx"
    doc = Document()
    doc.add_paragraph("Rohan Verma works at FinCore Labs in Bengaluru.")
    table = doc.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "Lead"
    table.rows[0].cells[1].text = "Product"
    table.rows[1].cells[0].text = "Meera Iyer"
    table.rows[1].cells[1].text = "CRM Software"
    doc.save(docx_path)
    docx_doc = parse_document(docx_path, UploadedFile.FileType.DOCX)
    assert any("Rohan Verma" in blk for blk in docx_doc.text_blocks)
    assert any("Meera Iyer" in blk for blk in docx_doc.text_blocks)

    # TXT
    txt_path = tmp_path / "raw.txt"
    txt_path.write_text("Line 1: Lead from LinkedIn\nLine 2: Interested in AI Copilot", encoding="utf-8")
    txt_doc = parse_document(txt_path, UploadedFile.FileType.TXT)
    assert len(txt_doc.text_blocks) == 2


@pytest.mark.django_db
def test_upload_api_validation_pasted_text_and_org_isolation(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    user1 = User.objects.create_user(email="u1@org1.example", password="Password123!", full_name="User One")
    user2 = User.objects.create_user(email="u2@org2.example", password="Password123!", full_name="User Two")
    org1 = Organization.objects.create(name="Org One")
    org2 = Organization.objects.create(name="Org Two")
    OrganizationMembership.objects.create(organization=org1, user=user1, role="ANALYST", is_default=True)
    OrganizationMembership.objects.create(organization=org2, user=user2, role="ANALYST", is_default=True)

    client = APIClient()
    client.force_authenticate(user=user1)

    # Reject invalid executable pretending to be txt
    bad_file = SimpleUploadedFile("payload.txt", b"MZ\x90\x00executable-header", content_type="text/plain")
    bad_res = client.post(reverse("upload-list-create"), {"files": [bad_file], "auto_process": "false"})
    assert bad_res.status_code == 400

    # Reject unsupported extension
    exe_file = SimpleUploadedFile("script.js", b"console.log(1)", content_type="application/javascript")
    ext_res = client.post(reverse("upload-list-create"), {"files": [exe_file], "auto_process": "false"})
    assert ext_res.status_code == 400

    # Accept pasted text + CSV file
    csv_file = SimpleUploadedFile(
        "contacts.csv",
        b"Name,Email,Company,Location\nJohn,john@abctech.example,ABC Technologies,Chennai\n",
        content_type="text/csv",
    )
    ok_res = client.post(
        reverse("upload-list-create"),
        {
            "files": [csv_file],
            "pasted_text": "John works at ABC Technologies in Chennai.",
            "title": "quick_note",
            "auto_process": "false",
        },
    )
    assert ok_res.status_code == 201
    created = ok_res.json()
    assert len(created) == 2
    upload_id = created[0]["id"]

    # Org 2 cannot view or delete Org 1's upload
    client.force_authenticate(user=user2)
    cross_get = client.get(reverse("upload-detail", kwargs={"upload_id": upload_id}))
    assert cross_get.status_code == 404
