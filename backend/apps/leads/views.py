from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.audit import record_audit_log
from apps.accounts.permissions import (
    HasOrganizationAccess,
    IsOrgAnalystOrAdmin,
    IsOrgReviewerOrAdmin,
    OrganizationScopedMixin,
)
from .cleaning import (
    normalize_company_name,
    normalize_email_address,
    normalize_person_name,
    normalize_phone_number,
    standardize_location,
)
from .models import Campaign, Company, DuplicateCandidate, Lead, LeadInterest, MarketingSource
from .serializers import (
    CampaignSerializer,
    CompanySerializer,
    DuplicateCandidateSerializer,
    LeadSerializer,
    MarketingSourceSerializer,
)


def apply_lead_filters(queryset, params):
    q = (params.get("search") or "").strip()
    if q:
        queryset = queryset.filter(
            Q(full_name__icontains=q)
            | Q(email__icontains=q)
            | Q(company__name__icontains=q)
            | Q(location__icontains=q)
            | Q(industry__icontains=q)
            | Q(interests__product_or_service__icontains=q)
        ).distinct()

    if params.get("name"):
        queryset = queryset.filter(full_name__icontains=params["name"].strip())
    if params.get("company"):
        queryset = queryset.filter(company__name__icontains=params["company"].strip())
    if params.get("location"):
        queryset = queryset.filter(location__icontains=params["location"].strip())
    if params.get("industry"):
        queryset = queryset.filter(industry__icontains=params["industry"].strip())
    if params.get("product"):
        queryset = queryset.filter(
            interests__product_or_service__icontains=params["product"].strip()
        ).distinct()
    if params.get("source"):
        queryset = queryset.filter(marketing_source__name__icontains=params["source"].strip())
    if params.get("campaign"):
        queryset = queryset.filter(campaign__name__icontains=params["campaign"].strip())
    if params.get("status"):
        queryset = queryset.filter(lead_status=params["status"].strip().upper())
    if params.get("needs_review") in ("true", "1", "yes"):
        queryset = queryset.filter(needs_review=True)
    return queryset


class LeadListCreateView(OrganizationScopedMixin, generics.ListCreateAPIView):
    serializer_class = LeadSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsOrgAnalystOrAdmin()]
        return [HasOrganizationAccess()]

    def get_queryset(self):
        qs = self.filter_queryset_by_org(
            Lead.objects.select_related(
                "company", "marketing_source", "campaign", "source_file"
            ).prefetch_related("interests")
        )
        return apply_lead_filters(qs, self.request.query_params)

    def create(self, request, *args, **kwargs):
        org = self.get_organization()
        data = request.data.copy()
        company_name = (data.pop("company_name", "") or "").strip()
        source_name = (data.pop("marketing_source_name", "") or "").strip()
        campaign_name = (data.pop("campaign_name", "") or "").strip()
        products = data.pop("products", []) or []

        norm_email, email_ok = normalize_email_address(data.get("email", ""))
        if not email_ok:
            return Response({"detail": "Invalid email address format."}, status=status.HTTP_400_BAD_REQUEST)
        norm_phone, _ = normalize_phone_number(data.get("phone", ""))
        canon_loc, norm_loc = standardize_location(data.get("location", ""))

        company_obj = None
        if company_name:
            company_obj, _ = Company.objects.get_or_create(
                organization=org,
                normalized_name=normalize_company_name(company_name) or company_name.lower(),
                defaults={"name": company_name, "location": canon_loc, "industry": data.get("industry", "")},
            )
        source_obj = None
        if source_name:
            source_obj, _ = MarketingSource.objects.get_or_create(
                organization=org,
                normalized_name=source_name.lower(),
                defaults={"name": source_name},
            )
        campaign_obj = None
        if campaign_name:
            campaign_obj, _ = Campaign.objects.get_or_create(
                organization=org,
                normalized_name=campaign_name.lower(),
                defaults={"name": campaign_name},
            )

        lead = Lead.objects.create(
            organization=org,
            company=company_obj,
            marketing_source=source_obj,
            campaign=campaign_obj,
            full_name=data.get("full_name", "").strip(),
            normalized_name=normalize_person_name(data.get("full_name", "")),
            email=norm_email,
            phone=data.get("phone", ""),
            normalized_phone=norm_phone,
            job_title=data.get("job_title", ""),
            location=canon_loc,
            normalized_location=norm_loc,
            industry=data.get("industry", ""),
            lead_status=data.get("lead_status", Lead.LeadStatus.NEW),
            conversion_stage=data.get("conversion_stage", ""),
            requirements_summary=data.get("requirements_summary", ""),
            extraction_method="MANUAL",
            confidence_score=1.0,
        )
        for p in products:
            p_str = str(p).strip()
            if p_str:
                LeadInterest.objects.get_or_create(
                    organization=org,
                    lead=lead,
                    normalized_product=p_str.lower(),
                    defaults={"product_or_service": p_str, "confidence_score": 1.0},
                )
        record_audit_log(
            request,
            action="LEAD_CREATED",
            resource_type="Lead",
            resource_id=str(lead.id),
            organization=org,
        )
        return Response(LeadSerializer(lead).data, status=status.HTTP_201_CREATED)


class LeadDetailView(OrganizationScopedMixin, APIView):
    def get_permissions(self):
        if self.request.method == "PATCH":
            return [IsOrgReviewerOrAdmin()]
        if self.request.method == "DELETE":
            return [IsOrgAnalystOrAdmin()]
        return [HasOrganizationAccess()]

    def get(self, request, lead_id):
        org = self.get_organization()
        lead = get_object_or_404(
            Lead.objects.select_related("company", "marketing_source", "campaign", "source_file").prefetch_related("interests"),
            id=lead_id,
            organization=org,
        )
        return Response(LeadSerializer(lead).data)

    def patch(self, request, lead_id):
        org = self.get_organization()
        lead = get_object_or_404(Lead, id=lead_id, organization=org)
        serializer = LeadSerializer(lead, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        if "full_name" in request.data:
            updated.normalized_name = normalize_person_name(updated.full_name)
        if "location" in request.data:
            canon_loc, norm_loc = standardize_location(updated.location)
            updated.location = canon_loc
            updated.normalized_location = norm_loc
        if "phone" in request.data:
            norm_phone, _ = normalize_phone_number(updated.phone)
            updated.normalized_phone = norm_phone
        updated.save()
        record_audit_log(
            request,
            action="LEAD_UPDATED",
            resource_type="Lead",
            resource_id=str(lead.id),
            organization=org,
        )
        return Response(LeadSerializer(updated).data)

    def delete(self, request, lead_id):
        org = self.get_organization()
        lead = get_object_or_404(Lead, id=lead_id, organization=org)
        lead.delete()
        record_audit_log(
            request,
            action="LEAD_DELETED",
            resource_type="Lead",
            resource_id=str(lead_id),
            organization=org,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class CompanyListView(OrganizationScopedMixin, generics.ListAPIView):
    serializer_class = CompanySerializer

    def get_queryset(self):
        qs = self.filter_queryset_by_org(
            Company.objects.annotate(lead_count=Count("leads", distinct=True))
        )
        q = (self.request.query_params.get("search") or "").strip()
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(industry__icontains=q) | Q(location__icontains=q))
        return qs


class CompanyDetailView(OrganizationScopedMixin, APIView):
    def get(self, request, company_id):
        org = self.get_organization()
        company = get_object_or_404(
            Company.objects.annotate(lead_count=Count("leads", distinct=True)),
            id=company_id,
            organization=org,
        )
        leads = Lead.objects.filter(organization=org, company=company).prefetch_related("interests")
        return Response(
            {
                "company": CompanySerializer(company).data,
                "leads": LeadSerializer(leads, many=True).data,
            }
        )


class CampaignListView(OrganizationScopedMixin, generics.ListAPIView):
    serializer_class = CampaignSerializer

    def get_queryset(self):
        return self.filter_queryset_by_org(
            Campaign.objects.annotate(lead_count=Count("leads", distinct=True))
        )


class MarketingSourceListView(OrganizationScopedMixin, generics.ListAPIView):
    serializer_class = MarketingSourceSerializer

    def get_queryset(self):
        return self.filter_queryset_by_org(
            MarketingSource.objects.annotate(lead_count=Count("leads", distinct=True))
        )


class DuplicateListView(OrganizationScopedMixin, generics.ListAPIView):
    serializer_class = DuplicateCandidateSerializer

    def get_queryset(self):
        qs = self.filter_queryset_by_org(
            DuplicateCandidate.objects.select_related(
                "lead_a__company", "lead_b__company", "lead_a__marketing_source", "lead_b__marketing_source"
            )
        )
        st = self.request.query_params.get("status")
        if st:
            qs = qs.filter(status=st.upper())
        return qs


class DuplicateResolveView(OrganizationScopedMixin, APIView):
    permission_classes = [IsOrgReviewerOrAdmin]

    def post(self, request, duplicate_id):
        org = self.get_organization()
        dup = get_object_or_404(DuplicateCandidate, id=duplicate_id, organization=org)
        action = (request.data.get("action") or "").upper()
        if action not in ("MERGE", "DISMISS"):
            return Response(
                {"detail": "action must be MERGE or DISMISS."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if action == "MERGE":
            dup.status = DuplicateCandidate.Status.MERGED
            dup.lead_b.is_duplicate = True
            dup.lead_b.lead_status = Lead.LeadStatus.DUPLICATE
            dup.lead_b.canonical_lead = dup.lead_a
            dup.lead_b.needs_review = False
            dup.lead_b.save(
                update_fields=["is_duplicate", "lead_status", "canonical_lead", "needs_review"]
            )
        else:
            dup.status = DuplicateCandidate.Status.DISMISSED
            dup.lead_b.needs_review = False
            dup.lead_b.save(update_fields=["needs_review"])

        dup.reviewed_by = request.user
        dup.reviewed_at = timezone.now()
        dup.save(update_fields=["status", "reviewed_by", "reviewed_at"])
        record_audit_log(
            request,
            action=f"DUPLICATE_{action}",
            resource_type="DuplicateCandidate",
            resource_id=str(dup.id),
            organization=org,
        )
        return Response(DuplicateCandidateSerializer(dup).data)
