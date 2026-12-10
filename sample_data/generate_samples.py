"""Generate synthetic multi-format marketing lead datasets for demonstration and E2E testing.

All names, emails, phones, and companies are 100% synthetic.
"""
from pathlib import Path
import pandas as pd
import pymupdf
from docx import Document

OUT_DIR = Path(__file__).resolve().parent


def generate_all() -> None:
    # 1. Synthetic CSV
    csv_rows = [
        {
            "Full Name": "John Carter",
            "Email": "john.carter@abctech-demo.example",
            "Phone": "+91 98400 10001",
            "Company": "ABC Technologies",
            "Job Title": "VP Engineering",
            "Location": "Chennai",
            "Industry": "SaaS",
            "Marketing Source": "LinkedIn",
            "Campaign": "Q1 Enterprise Cloud",
            "Product Interest": "CRM Software",
            "Lead Status": "QUALIFIED",
            "Conversion Stage": "Demo Scheduled",
            "Interaction Date": "2026-01-14",
            "Notes": "Evaluating CRM Software for 120 sales reps.",
        },
        {
            "Full Name": "Priya Nair",
            "Email": "priya.nair@cloudscale-demo.example",
            "Phone": "+91 98400 10002",
            "Company": "CloudScale India Pvt. Ltd.",
            "Job Title": "Head of Operations",
            "Location": "Bangalore",
            "Industry": "FinTech",
            "Marketing Source": "Google Ads",
            "Campaign": "FinTech Automation Drive",
            "Product Interest": "Analytics Suite, AI Copilot",
            "Lead Status": "QUALIFIED",
            "Conversion Stage": "Proposal Sent",
            "Interaction Date": "2026-02-05",
            "Notes": "Interested in Analytics Suite and AI Copilot integration.",
        },
        {
            "Full Name": "Priya Nair Duplicate",
            "Email": "priya.nair@cloudscale-demo.example",
            "Phone": "+91 98400 10002",
            "Company": "CloudScale India",
            "Job Title": "Head of Operations",
            "Location": "Bengaluru",
            "Industry": "FinTech",
            "Marketing Source": "Google Ads",
            "Campaign": "FinTech Automation Drive",
            "Product Interest": "Analytics Suite",
            "Lead Status": "NEW",
            "Conversion Stage": "",
            "Interaction Date": "2026-02-09",
            "Notes": "Follow-up webinar form submission (same email).",
        },
        {
            "Full Name": "Arjun Mehta",
            "Email": "arjun@medipulse-demo.example",
            "Phone": "+91 98400 10003",
            "Company": "MediPulse Diagnostics",
            "Job Title": "IT Director",
            "Location": "Mumbai",
            "Industry": "Healthcare",
            "Marketing Source": "Webinar",
            "Campaign": "Healthcare Data Summit",
            "Product Interest": "Data Warehouse Connector",
            "Lead Status": "CONTACTED",
            "Conversion Stage": "Discovery Call",
            "Interaction Date": "2026-02-19",
            "Notes": "Needs HIPAA-ready pipeline.",
        },
        {
            "Full Name": "Sneha Kulkarni",
            "Email": "",
            "Phone": "+91 98400 10004",
            "Company": "RetailNova Corp.",
            "Job Title": "Marketing Manager",
            "Location": "Pune",
            "Industry": "Retail",
            "Marketing Source": "Meta Ads",
            "Campaign": "Retail Omni-Channel",
            "Product Interest": "CRM Software",
            "Lead Status": "UNQUALIFIED",
            "Conversion Stage": "",
            "Interaction Date": "2026-03-02",
            "Notes": "Missing email address; budget cycle next year.",
        },
    ]
    pd.DataFrame(csv_rows).to_csv(OUT_DIR / "leads_enterprise_q1.csv", index=False)

    # 2. Synthetic Excel (.xlsx)
    xlsx_rows = [
        {
            "Name": "Karthik Subramanian",
            "Email": "karthik@abctech-demo.example",
            "Phone": "+91 98400 10005",
            "Company": "ABC Technologies Inc.",
            "Title": "Revenue Ops Lead",
            "City": "Chennai",
            "Industry": "SaaS",
            "Source": "LinkedIn",
            "Campaign": "Q1 Enterprise Cloud",
            "Product": "CRM Software",
            "Status": "QUALIFIED",
            "Stage": "Demo Scheduled",
            "Date": "2026-03-11",
        },
        {
            "Name": "John Carter",
            "Email": "",
            "Phone": "",
            "Company": "Northbridge Logistics",
            "Title": "Procurement Manager",
            "City": "Hyderabad",
            "Industry": "Logistics",
            "Source": "Trade Show",
            "Campaign": "SupplyChain Expo 2026",
            "Product": "Fleet Analytics",
            "Status": "NEW",
            "Stage": "",
            "Date": "2026-03-18",
        },
    ]
    pd.DataFrame(xlsx_rows).to_excel(OUT_DIR / "event_attendees_apac.xlsx", index=False)

    # 3. Synthetic PDF
    pdf = pymupdf.open()
    page = pdf.new_page()
    pdf_lines = [
        "Regional Partner Field Brief - South India",
        "",
        "John works at ABC Technologies in Chennai. He is interested in CRM software and discovered our company through LinkedIn.",
        "",
        "Ananya Rao works at FinCore Labs in Bengaluru. She is interested in Analytics Suite and discovered our company through Webinar.",
    ]
    y = 72
    for line in pdf_lines:
        page.insert_text((60, y), line, fontsize=11)
        y += 22
    pdf.save(OUT_DIR / "partner_brief_chennai.pdf")
    pdf.close()

    # 4. Synthetic DOCX
    doc = Document()
    doc.add_heading("Q1 Webinar & Inbound Discovery Notes", level=1)
    doc.add_paragraph(
        "Rohan Verma works at CloudScale India in Bengaluru. He is interested in AI Copilot and discovered our company through Google Ads."
    )
    table = doc.add_table(rows=3, cols=5)
    headers = ["Name", "Email", "Company", "Location", "Product"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    r1 = ["Divya Menon", "divya@edspark-demo.example", "EdSpark Learning", "Kochi", "CRM Software"]
    r2 = ["Vikram Desai", "vikram@finbridge-demo.example", "FinBridge Partners", "Mumbai", "Analytics Suite"]
    for i, v in enumerate(r1):
        table.rows[1].cells[i].text = v
    for i, v in enumerate(r2):
        table.rows[2].cells[i].text = v
    doc.save(OUT_DIR / "webinar_notes_crm.docx")


if __name__ == "__main__":
    generate_all()
    print(f"Generated synthetic datasets in {OUT_DIR}")
