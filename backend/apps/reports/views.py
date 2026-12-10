import csv
import io
from django.db.models import Count
from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.audit import record_audit_log
from apps.accounts.permissions import OrganizationScopedMixin
from apps.ingestion.models import ProcessingJob
from apps.leads.models import Company, Lead
from apps.leads.views import apply_lead_filters


def _applied_filters_summary(params) -> dict[str, str]:
    keys = ["search", "name", "company", "location", "industry", "product", "source", "campaign", "status"]
    return {k: params[k] for k in keys if params.get(k)}


class LeadsExportView(OrganizationScopedMixin, APIView):
    def get(self, request):
        org = self.get_organization()
        fmt = (request.query_params.get("export_format") or request.query_params.get("format") or "csv").lower()
        if fmt not in ("csv", "xlsx", "pdf"):
            return Response({"detail": "Unsupported format. Use csv, xlsx, or pdf."}, status=status.HTTP_400_BAD_REQUEST)

        qs = Lead.objects.filter(organization=org).select_related(
            "company", "marketing_source", "campaign", "source_file"
        ).prefetch_related("interests")
        qs = apply_lead_filters(qs, request.query_params)
        leads = list(qs[:1000])
        generated_at = timezone.now().strftime("%Y-%m-%d %H:%M:%S UTC")
        filters_used = _applied_filters_summary(request.query_params)

        headers = [
            "Full Name",
            "Email",
            "Phone",
            "Company",
            "Job Title",
            "Location",
            "Industry",
            "Marketing Source",
            "Campaign",
            "Interests",
            "Status",
            "Confidence",
            "Source File",
        ]
        rows = [
            [
                l.full_name,
                l.email,
                l.normalized_phone or l.phone,
                l.company.name if l.company else "",
                l.job_title,
                l.location,
                l.industry,
                l.marketing_source.name if l.marketing_source else "",
                l.campaign.name if l.campaign else "",
                ", ".join(i.product_or_service for i in l.interests.all()),
                l.lead_status,
                f"{l.confidence_score:.2f}",
                l.source_file.original_filename if l.source_file else "",
            ]
            for l in leads
        ]

        record_audit_log(
            request,
            action="LEADS_EXPORTED",
            resource_type="Report",
            organization=org,
            metadata={"format": fmt, "count": len(rows), "filters": filters_used},
        )

        if fmt == "csv":
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow([f"# Generated: {generated_at}", f"Organization: {org.name}", f"Filters: {filters_used or 'None'}"])
            writer.writerow(headers)
            writer.writerows(rows)
            resp = HttpResponse(buf.getvalue(), content_type="text/csv")
            resp["Content-Disposition"] = 'attachment; filename="leads_export.csv"'
            return resp

        if fmt == "xlsx":
            wb = Workbook()
            ws = wb.active
            ws.title = "Leads"
            ws.append(["Organization", org.name, "Generated At", generated_at, "Filters", str(filters_used or "None")])
            ws.append([])
            ws.append(headers)
            for row in rows:
                ws.append(row)
            out = io.BytesIO()
            wb.save(out)
            out.seek(0)
            resp = HttpResponse(
                out.read(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            resp["Content-Disposition"] = 'attachment; filename="leads_export.xlsx"'
            return resp

        # PDF
        out = io.BytesIO()
        doc = SimpleDocTemplate(out, pagesize=letter)
        styles = getSampleStyleSheet()
        story = [
            Paragraph(f"Marketing Lead Export — {org.name}", styles["Title"]),
            Paragraph(f"Generated: {generated_at} | Applied Filters: {filters_used or 'None'} | Total Records: {len(rows)}", styles["Normal"]),
            Spacer(1, 12),
        ]
        table_data = [["Name", "Email", "Company", "Location", "Source", "Status"]]
        for l in leads[:100]:
            table_data.append(
                [
                    l.full_name[:25],
                    l.email[:28],
                    (l.company.name if l.company else "")[:22],
                    l.location[:18],
                    (l.marketing_source.name if l.marketing_source else "")[:16],
                    l.lead_status,
                ]
            )
        tbl = Table(table_data, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B132B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(tbl)
        doc.build(story)
        out.seek(0)
        resp = HttpResponse(out.read(), content_type="application/pdf")
        resp["Content-Disposition"] = 'attachment; filename="leads_export.pdf"'
        return resp


class AnalyticsSummaryExportView(OrganizationScopedMixin, APIView):
    def get(self, request):
        org = self.get_organization()
        fmt = (request.query_params.get("export_format") or request.query_params.get("format") or "pdf").lower()
        generated_at = timezone.now().strftime("%Y-%m-%d %H:%M:%S UTC")

        active_leads = Lead.objects.filter(organization=org, is_duplicate=False)
        total_leads = active_leads.count()
        unique_companies = Company.objects.filter(organization=org).count()
        qualified = active_leads.filter(lead_status=Lead.LeadStatus.QUALIFIED).count()
        duplicates = Lead.objects.filter(organization=org, is_duplicate=True).count()
        jobs = list(ProcessingJob.objects.filter(organization=org).select_related("uploaded_file")[:25])

        by_source = list(
            active_leads.filter(marketing_source__isnull=False)
            .values("marketing_source__name")
            .annotate(count=Count("id"))
            .order_by("-count")[:10]
        )

        if fmt == "xlsx":
            wb = Workbook()
            ws = wb.active
            ws.title = "Analytics Summary"
            ws.append(["Organization", org.name])
            ws.append(["Generated At", generated_at])
            ws.append([])
            ws.append(["Metric", "Value"])
            ws.append(["Total Leads", total_leads])
            ws.append(["Unique Companies", unique_companies])
            ws.append(["Qualified Leads", qualified])
            ws.append(["Duplicate Records", duplicates])
            ws.append([])
            ws.append(["Marketing Source", "Lead Count"])
            for s in by_source:
                ws.append([s["marketing_source__name"], s["count"]])

            ws2 = wb.create_sheet("Processing Reports")
            ws2.append(["File", "Status", "Records Extracted", "Entities", "Relationships", "Duplicates", "Created At"])
            for j in jobs:
                ws2.append([
                    j.uploaded_file.original_filename,
                    j.status,
                    j.records_extracted,
                    j.entities_created,
                    j.relationships_created,
                    j.duplicates_found,
                    j.created_at.strftime("%Y-%m-%d %H:%M"),
                ])
            out = io.BytesIO()
            wb.save(out)
            out.seek(0)
            resp = HttpResponse(
                out.read(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            resp["Content-Disposition"] = 'attachment; filename="analytics_summary.xlsx"'
            return resp

        # PDF Summary
        out = io.BytesIO()
        doc = SimpleDocTemplate(out, pagesize=letter)
        styles = getSampleStyleSheet()
        story = [
            Paragraph(f"Marketing Intelligence Summary — {org.name}", styles["Title"]),
            Paragraph(f"Generated: {generated_at}", styles["Normal"]),
            Spacer(1, 12),
            Paragraph("Key Performance Indicators", styles["Heading2"]),
        ]
        kpi_tbl = Table(
            [
                ["Metric", "Count"],
                ["Total Leads", str(total_leads)],
                ["Unique Companies", str(unique_companies)],
                ["Qualified Leads", str(qualified)],
                ["Duplicate Records", str(duplicates)],
            ]
        )
        kpi_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B132B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(kpi_tbl)
        story.append(Spacer(1, 14))
        story.append(Paragraph("Recent Processing Jobs", styles["Heading2"]))
        job_rows = [["File", "Status", "Leads", "Entities", "Relations"]]
        for j in jobs[:15]:
            job_rows.append(
                [
                    j.uploaded_file.original_filename[:32],
                    j.status,
                    str(j.records_extracted),
                    str(j.entities_created),
                    str(j.relationships_created),
                ]
            )
        job_tbl = Table(job_rows, repeatRows=1)
        job_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1C2541")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ]
            )
        )
        story.append(job_tbl)
        doc.build(story)
        out.seek(0)
        resp = HttpResponse(out.read(), content_type="application/pdf")
        resp["Content-Disposition"] = 'attachment; filename="analytics_summary.pdf"'
        return resp
