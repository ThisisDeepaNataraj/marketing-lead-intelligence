from datetime import datetime
from django.db.models import Count, Q
from django.db.models.functions import Coalesce, TruncMonth
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import OrganizationScopedMixin
from apps.leads.models import Campaign, Company, Lead, LeadInterest, MarketingSource


def _filtered_leads(org, params):
    qs = Lead.objects.filter(organization=org)
    date_from = params.get("date_from")
    date_to = params.get("date_to")
    if date_from:
        try:
            dt = datetime.strptime(date_from, "%Y-%m-%d").date()
            qs = qs.filter(Q(interaction_date__gte=dt) | Q(interaction_date__isnull=True, created_at__date__gte=dt))
        except ValueError:
            pass
    if date_to:
        try:
            dt = datetime.strptime(date_to, "%Y-%m-%d").date()
            qs = qs.filter(Q(interaction_date__lte=dt) | Q(interaction_date__isnull=True, created_at__date__lte=dt))
        except ValueError:
            pass
    return qs


class AnalyticsKPIView(OrganizationScopedMixin, APIView):
    def get(self, request):
        org = self.get_organization()
        leads = _filtered_leads(org, request.query_params)
        active_leads = leads.filter(is_duplicate=False)

        return Response(
            {
                "total_leads": active_leads.count(),
                "unique_companies": Company.objects.filter(organization=org).count(),
                "qualified_leads": active_leads.filter(lead_status=Lead.LeadStatus.QUALIFIED).count(),
                "unqualified_leads": active_leads.filter(lead_status=Lead.LeadStatus.UNQUALIFIED).count(),
                "duplicate_records": leads.filter(is_duplicate=True).count(),
                "total_campaigns": Campaign.objects.filter(organization=org).count(),
                "total_marketing_sources": MarketingSource.objects.filter(organization=org).count(),
                "needs_review_count": active_leads.filter(needs_review=True).count(),
            }
        )


class AnalyticsDistributionsView(OrganizationScopedMixin, APIView):
    def get(self, request):
        org = self.get_organization()
        leads = _filtered_leads(org, request.query_params).filter(is_duplicate=False)

        by_location = [
            {"name": row["location"] or "Unspecified", "count": row["count"]}
            for row in leads.exclude(location="")
            .values("location")
            .annotate(count=Count("id"))
            .order_by("-count")[:12]
        ]
        by_industry = [
            {"name": row["industry"] or "Unspecified", "count": row["count"]}
            for row in leads.exclude(industry="")
            .values("industry")
            .annotate(count=Count("id"))
            .order_by("-count")[:12]
        ]
        by_company = [
            {"name": row["company__name"], "count": row["count"]}
            for row in leads.filter(company__isnull=False)
            .values("company__name")
            .annotate(count=Count("id"))
            .order_by("-count")[:12]
        ]
        by_source = [
            {"name": row["marketing_source__name"], "count": row["count"]}
            for row in leads.filter(marketing_source__isnull=False)
            .values("marketing_source__name")
            .annotate(count=Count("id"))
            .order_by("-count")[:12]
        ]
        by_status = [
            {"name": row["lead_status"], "count": row["count"]}
            for row in leads.values("lead_status").annotate(count=Count("id")).order_by("-count")
        ]
        by_campaign = [
            {
                "name": row["campaign__name"],
                "count": row["count"],
                "qualified_count": row["qualified_count"],
            }
            for row in leads.filter(campaign__isnull=False)
            .values("campaign__name")
            .annotate(
                count=Count("id"),
                qualified_count=Count("id", filter=Q(lead_status=Lead.LeadStatus.QUALIFIED)),
            )
            .order_by("-count")[:12]
        ]
        top_products = [
            {"name": row["product_or_service"], "count": row["count"]}
            for row in LeadInterest.objects.filter(organization=org, lead__in=leads)
            .values("product_or_service")
            .annotate(count=Count("id"))
            .order_by("-count")[:10]
        ]

        return Response(
            {
                "by_location": by_location,
                "by_industry": by_industry,
                "by_company": by_company,
                "by_source": by_source,
                "by_status": by_status,
                "by_campaign": by_campaign,
                "top_products": top_products,
            }
        )


class AnalyticsTrendsView(OrganizationScopedMixin, APIView):
    def get(self, request):
        org = self.get_organization()
        leads = _filtered_leads(org, request.query_params).filter(is_duplicate=False)
        rows = (
            leads.annotate(
                effective_date=Coalesce("interaction_date", "created_at__date"),
            )
            .annotate(month=TruncMonth("effective_date"))
            .values("month")
            .annotate(
                leads=Count("id"),
                qualified=Count("id", filter=Q(lead_status=Lead.LeadStatus.QUALIFIED)),
            )
            .order_by("month")
        )
        series = [
            {
                "month": row["month"].strftime("%Y-%m") if row["month"] else "Unknown",
                "leads": row["leads"],
                "qualified": row["qualified"],
            }
            for row in rows
        ]
        return Response({"monthly_trends": series})


class AnalyticsFunnelView(OrganizationScopedMixin, APIView):
    def get(self, request):
        org = self.get_organization()
        leads = _filtered_leads(org, request.query_params).filter(is_duplicate=False)
        staged = leads.exclude(conversion_stage="")
        if not staged.exists():
            return Response(
                {
                    "available": False,
                    "reason": "No conversion-stage data exists in the current dataset.",
                    "stages": [],
                }
            )
        rows = (
            staged.values("conversion_stage")
            .annotate(count=Count("id"))
            .order_by("-count")
        )
        return Response(
            {
                "available": True,
                "stages": [{"stage": r["conversion_stage"], "count": r["count"]} for r in rows],
            }
        )
