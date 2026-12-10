from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import OrganizationScopedMixin
from apps.extraction.llm_provider import get_llm_provider
from apps.leads.models import Company, Lead, LeadInterest
from apps.leads.serializers import CompanySerializer, LeadSerializer


class NaturalLanguageSearchView(OrganizationScopedMixin, APIView):
    def post(self, request):
        org = self.get_organization()
        query = (request.data.get("query") or "").strip()
        if not query:
            return Response({"detail": "query is required."}, status=status.HTTP_400_BAD_REQUEST)
        if len(query) > 400:
            return Response({"detail": "query must be 400 characters or fewer."}, status=status.HTTP_400_BAD_REQUEST)

        provider = get_llm_provider()
        intent = provider.parse_search_intent(query)

        if intent.target == "companies":
            comp_qs = Company.objects.filter(organization=org).annotate(
                lead_count=Count("leads", distinct=True)
            )
            if intent.company_name:
                comp_qs = comp_qs.filter(name__icontains=intent.company_name)
            if intent.location:
                comp_qs = comp_qs.filter(
                    Q(location__icontains=intent.location) | Q(leads__location__icontains=intent.location)
                ).distinct()
            if intent.industry:
                comp_qs = comp_qs.filter(industry__icontains=intent.industry)
            if intent.marketing_source:
                comp_qs = comp_qs.filter(
                    leads__marketing_source__name__icontains=intent.marketing_source
                ).distinct()
            if intent.product:
                comp_qs = comp_qs.filter(
                    leads__interests__product_or_service__icontains=intent.product
                ).distinct()
            if intent.free_text:
                comp_qs = comp_qs.filter(
                    Q(name__icontains=intent.free_text) | Q(industry__icontains=intent.free_text)
                )
            items = list(comp_qs[:50])
            return Response(
                {
                    "query": query,
                    "target": "companies",
                    "intent": intent.model_dump(),
                    "total_count": len(items),
                    "results": CompanySerializer(items, many=True).data,
                }
            )

        lead_qs = (
            Lead.objects.filter(organization=org, is_duplicate=False)
            .select_related("company", "marketing_source", "campaign", "source_file")
            .prefetch_related("interests")
        )
        if intent.person_name:
            lead_qs = lead_qs.filter(full_name__icontains=intent.person_name)
        if intent.company_name:
            lead_qs = lead_qs.filter(company__name__icontains=intent.company_name)
        if intent.location:
            lead_qs = lead_qs.filter(
                Q(location__icontains=intent.location) | Q(company__location__icontains=intent.location)
            )
        if intent.industry:
            lead_qs = lead_qs.filter(industry__icontains=intent.industry)
        if intent.product:
            lead_qs = lead_qs.filter(interests__product_or_service__icontains=intent.product).distinct()
        if intent.marketing_source:
            lead_qs = lead_qs.filter(marketing_source__name__icontains=intent.marketing_source)
        if intent.campaign:
            lead_qs = lead_qs.filter(campaign__name__icontains=intent.campaign)
        if intent.lead_status:
            lead_qs = lead_qs.filter(lead_status=intent.lead_status.upper())
        if intent.free_text:
            lead_qs = lead_qs.filter(
                Q(full_name__icontains=intent.free_text)
                | Q(company__name__icontains=intent.free_text)
                | Q(location__icontains=intent.free_text)
                | Q(requirements_summary__icontains=intent.free_text)
                | Q(interests__product_or_service__icontains=intent.free_text)
            ).distinct()

        items = list(lead_qs[:60])
        return Response(
            {
                "query": query,
                "target": "leads",
                "intent": intent.model_dump(),
                "total_count": len(items),
                "results": LeadSerializer(items, many=True).data,
            }
        )


class AIInsightsView(OrganizationScopedMixin, APIView):
    def _build_insights(self, org):
        leads = Lead.objects.filter(organization=org, is_duplicate=False)
        total_leads = leads.count()

        by_source = [
            {"name": r["marketing_source__name"], "count": r["count"]}
            for r in leads.filter(marketing_source__isnull=False)
            .values("marketing_source__name")
            .annotate(count=Count("id"))
            .order_by("-count")[:10]
        ]
        by_location = [
            {"name": r["location"], "count": r["count"]}
            for r in leads.exclude(location="")
            .values("location")
            .annotate(count=Count("id"))
            .order_by("-count")[:10]
        ]
        by_industry = [
            {"name": r["industry"], "count": r["count"]}
            for r in leads.exclude(industry="")
            .values("industry")
            .annotate(count=Count("id"))
            .order_by("-count")[:10]
        ]
        by_campaign = [
            {
                "name": r["campaign__name"],
                "count": r["count"],
                "qualified_count": r["qualified_count"],
            }
            for r in leads.filter(campaign__isnull=False)
            .values("campaign__name")
            .annotate(
                count=Count("id"),
                qualified_count=Count("id", filter=Q(lead_status=Lead.LeadStatus.QUALIFIED)),
            )
            .order_by("-count")[:10]
        ]
        top_products = [
            {"name": r["product_or_service"], "count": r["count"]}
            for r in LeadInterest.objects.filter(organization=org, lead__in=leads)
            .values("product_or_service")
            .annotate(count=Count("id"))
            .order_by("-count")[:10]
        ]

        observed_stats = {
            "total_leads": total_leads,
            "unique_companies": Company.objects.filter(organization=org).count(),
            "by_source": by_source,
            "by_location": by_location,
            "by_industry": by_industry,
            "by_campaign": by_campaign,
            "top_products": top_products,
        }
        provider = get_llm_provider()
        insights = [i.model_dump() for i in provider.generate_insights(observed_stats)]
        return {
            "generated_at": timezone.now().isoformat(),
            "provider": provider.provider_name,
            "observed_summary": observed_stats,
            "insights": insights,
        }

    def get(self, request):
        return Response(self._build_insights(self.get_organization()))

    def post(self, request):
        return Response(self._build_insights(self.get_organization()))
