import uuid
from django.conf import settings
from django.db import models
from apps.accounts.models import Organization
from apps.ingestion.models import UploadedFile


class GraphSyncStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    SYNCED = "SYNCED", "Synced"
    FAILED = "FAILED", "Failed"


class Company(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="companies"
    )
    name = models.CharField(max_length=255)
    normalized_name = models.CharField(max_length=255)
    industry = models.CharField(max_length=150, blank=True, default="")
    location = models.CharField(max_length=200, blank=True, default="")
    country = models.CharField(max_length=120, blank=True, default="")
    website = models.URLField(max_length=300, blank=True, default="")
    metadata_json = models.JSONField(default=dict, blank=True)
    graph_sync_status = models.CharField(
        max_length=16, choices=GraphSyncStatus.choices, default=GraphSyncStatus.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "companies"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "normalized_name"],
                name="uniq_company_org_normalized_name",
            )
        ]
        indexes = [
            models.Index(fields=["organization", "industry"]),
            models.Index(fields=["organization", "location"]),
        ]

    def __str__(self) -> str:
        return self.name


class Campaign(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="campaigns"
    )
    name = models.CharField(max_length=255)
    normalized_name = models.CharField(max_length=255)
    channel = models.CharField(max_length=120, blank=True, default="")
    status = models.CharField(max_length=40, default="ACTIVE")
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "campaigns"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "normalized_name"],
                name="uniq_campaign_org_normalized_name",
            )
        ]

    def __str__(self) -> str:
        return self.name


class MarketingSource(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="marketing_sources"
    )
    name = models.CharField(max_length=150)
    normalized_name = models.CharField(max_length=150)
    category = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "marketing_sources"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "normalized_name"],
                name="uniq_source_org_normalized_name",
            )
        ]

    def __str__(self) -> str:
        return self.name


class Lead(models.Model):
    class LeadStatus(models.TextChoices):
        NEW = "NEW", "New"
        CONTACTED = "CONTACTED", "Contacted"
        QUALIFIED = "QUALIFIED", "Qualified"
        UNQUALIFIED = "UNQUALIFIED", "Unqualified"
        CONVERTED = "CONVERTED", "Converted"
        DUPLICATE = "DUPLICATE", "Duplicate"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="leads"
    )
    company = models.ForeignKey(
        Company, on_delete=models.SET_NULL, null=True, blank=True, related_name="leads"
    )
    marketing_source = models.ForeignKey(
        MarketingSource, on_delete=models.SET_NULL, null=True, blank=True, related_name="leads"
    )
    campaign = models.ForeignKey(
        Campaign, on_delete=models.SET_NULL, null=True, blank=True, related_name="leads"
    )
    source_file = models.ForeignKey(
        UploadedFile, on_delete=models.SET_NULL, null=True, blank=True, related_name="leads"
    )
    full_name = models.CharField(max_length=255)
    normalized_name = models.CharField(max_length=255, db_index=True)
    email = models.EmailField(max_length=255, blank=True, default="")
    phone = models.CharField(max_length=64, blank=True, default="")
    normalized_phone = models.CharField(max_length=32, blank=True, default="")
    job_title = models.CharField(max_length=180, blank=True, default="")
    location = models.CharField(max_length=200, blank=True, default="")
    normalized_location = models.CharField(max_length=200, blank=True, default="")
    industry = models.CharField(max_length=150, blank=True, default="")
    lead_status = models.CharField(
        max_length=20, choices=LeadStatus.choices, default=LeadStatus.NEW
    )
    conversion_stage = models.CharField(max_length=64, blank=True, default="")
    interaction_date = models.DateField(null=True, blank=True)
    requirements_summary = models.TextField(blank=True, default="")
    source_snippet = models.TextField(blank=True, default="")
    extraction_method = models.CharField(max_length=32, blank=True, default="HYBRID")
    confidence_score = models.FloatField(default=0.8)
    needs_review = models.BooleanField(default=False)
    is_duplicate = models.BooleanField(default=False)
    canonical_lead = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="duplicate_copies"
    )
    field_confidence_json = models.JSONField(default=dict, blank=True)
    graph_sync_status = models.CharField(
        max_length=16, choices=GraphSyncStatus.choices, default=GraphSyncStatus.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "leads"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "email"]),
            models.Index(fields=["organization", "normalized_phone"]),
            models.Index(fields=["organization", "lead_status"]),
            models.Index(fields=["organization", "normalized_location"]),
            models.Index(fields=["organization", "industry"]),
            models.Index(fields=["organization", "interaction_date"]),
            models.Index(fields=["organization", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.email or self.normalized_phone or 'no-contact'})"


class LeadInterest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="lead_interests"
    )
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="interests")
    product_or_service = models.CharField(max_length=255)
    normalized_product = models.CharField(max_length=255)
    interest_level = models.CharField(max_length=40, blank=True, default="EXPLICIT")
    source_snippet = models.TextField(blank=True, default="")
    confidence_score = models.FloatField(default=0.8)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "lead_interests"
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "lead", "normalized_product"],
                name="uniq_lead_interest_product",
            )
        ]

    def __str__(self) -> str:
        return f"{self.lead.full_name} -> {self.product_or_service}"


class DuplicateCandidate(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Review"
        MERGED = "MERGED", "Merged"
        DISMISSED = "DISMISSED", "Dismissed (Distinct People)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="duplicate_candidates"
    )
    lead_a = models.ForeignKey(
        Lead, on_delete=models.CASCADE, related_name="duplicate_candidates_as_a"
    )
    lead_b = models.ForeignKey(
        Lead, on_delete=models.CASCADE, related_name="duplicate_candidates_as_b"
    )
    match_reason = models.CharField(max_length=255)
    similarity_score = models.FloatField(default=0.0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "duplicate_candidates"
        ordering = ["-similarity_score", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "lead_a", "lead_b"],
                name="uniq_duplicate_pair_org",
            )
        ]
