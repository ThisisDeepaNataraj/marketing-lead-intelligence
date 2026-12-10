from rest_framework import serializers
from .models import Campaign, Company, DuplicateCandidate, Lead, LeadInterest, MarketingSource


class LeadInterestSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadInterest
        fields = [
            "id",
            "product_or_service",
            "interest_level",
            "source_snippet",
            "confidence_score",
        ]


class LeadSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True, default="")
    marketing_source_name = serializers.CharField(
        source="marketing_source.name", read_only=True, default=""
    )
    campaign_name = serializers.CharField(source="campaign.name", read_only=True, default="")
    source_file_id = serializers.UUIDField(source="source_file.id", read_only=True, default=None)
    source_file_name = serializers.CharField(
        source="source_file.original_filename", read_only=True, default=""
    )
    interests = LeadInterestSerializer(many=True, read_only=True)

    class Meta:
        model = Lead
        fields = [
            "id",
            "full_name",
            "email",
            "phone",
            "normalized_phone",
            "job_title",
            "company",
            "company_name",
            "location",
            "normalized_location",
            "industry",
            "marketing_source",
            "marketing_source_name",
            "campaign",
            "campaign_name",
            "source_file_id",
            "source_file_name",
            "lead_status",
            "conversion_stage",
            "interaction_date",
            "requirements_summary",
            "source_snippet",
            "extraction_method",
            "confidence_score",
            "needs_review",
            "is_duplicate",
            "field_confidence_json",
            "graph_sync_status",
            "interests",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "normalized_phone",
            "normalized_location",
            "source_file_id",
            "source_file_name",
            "graph_sync_status",
            "created_at",
            "updated_at",
        ]


class CompanySerializer(serializers.ModelSerializer):
    lead_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Company
        fields = [
            "id",
            "name",
            "normalized_name",
            "industry",
            "location",
            "country",
            "website",
            "lead_count",
            "graph_sync_status",
            "created_at",
        ]


class CampaignSerializer(serializers.ModelSerializer):
    lead_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Campaign
        fields = ["id", "name", "channel", "status", "start_date", "end_date", "lead_count"]


class MarketingSourceSerializer(serializers.ModelSerializer):
    lead_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = MarketingSource
        fields = ["id", "name", "category", "lead_count"]


class DuplicateCandidateSerializer(serializers.ModelSerializer):
    lead_a = LeadSerializer(read_only=True)
    lead_b = LeadSerializer(read_only=True)

    class Meta:
        model = DuplicateCandidate
        fields = [
            "id",
            "lead_a",
            "lead_b",
            "match_reason",
            "similarity_score",
            "status",
            "reviewed_at",
            "created_at",
        ]
