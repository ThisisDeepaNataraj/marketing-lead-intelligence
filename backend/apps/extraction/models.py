import uuid
from django.conf import settings
from django.db import models
from apps.accounts.models import Organization
from apps.ingestion.models import UploadedFile
from apps.leads.models import GraphSyncStatus


class ExtractedEntity(models.Model):
    class EntityType(models.TextChoices):
        PERSON = "PERSON", "Person"
        ORGANIZATION = "ORGANIZATION", "Organization"
        LOCATION = "LOCATION", "Location"
        PRODUCT = "PRODUCT", "Product"
        INDUSTRY = "INDUSTRY", "Industry"
        CAMPAIGN = "CAMPAIGN", "Campaign"
        MARKETING_SOURCE = "MARKETING_SOURCE", "Marketing Source"
        JOB_TITLE = "JOB_TITLE", "Job Title"

    class ExtractionMethod(models.TextChoices):
        REGEX = "REGEX", "Regex"
        PANDAS = "PANDAS", "Pandas Tabular"
        SPACY = "SPACY", "spaCy NLP"
        LLM = "LLM", "LLM"
        OCR = "OCR", "Tesseract OCR"
        HYBRID = "HYBRID", "Hybrid"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="extracted_entities"
    )
    source_file = models.ForeignKey(
        UploadedFile, on_delete=models.CASCADE, related_name="extracted_entities"
    )
    entity_type = models.CharField(max_length=24, choices=EntityType.choices)
    raw_value = models.CharField(max_length=500)
    normalized_value = models.CharField(max_length=500)
    source_snippet = models.TextField(blank=True, default="")
    confidence_score = models.FloatField(default=0.8)
    extraction_method = models.CharField(
        max_length=16, choices=ExtractionMethod.choices, default=ExtractionMethod.HYBRID
    )
    needs_verification = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    linked_record_type = models.CharField(max_length=64, blank=True, default="")
    linked_record_id = models.UUIDField(null=True, blank=True)
    extracted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "extracted_entities"
        ordering = ["-extracted_at"]
        indexes = [
            models.Index(fields=["organization", "entity_type", "normalized_value"]),
            models.Index(fields=["organization", "source_file"]),
            models.Index(fields=["organization", "needs_verification"]),
        ]

    def __str__(self) -> str:
        return f"{self.entity_type}: {self.normalized_value}"


class ExtractedRelationship(models.Model):
    class RelationshipType(models.TextChoices):
        WORKS_AT = "WORKS_AT", "WORKS_AT"
        LOCATED_IN = "LOCATED_IN", "LOCATED_IN"
        INTERESTED_IN = "INTERESTED_IN", "INTERESTED_IN"
        ACQUIRED_THROUGH = "ACQUIRED_THROUGH", "ACQUIRED_THROUGH"
        BELONGS_TO = "BELONGS_TO", "BELONGS_TO"
        GENERATED_BY = "GENERATED_BY", "GENERATED_BY"
        RESPONDED_TO = "RESPONDED_TO", "RESPONDED_TO"
        ASSOCIATED_WITH = "ASSOCIATED_WITH", "ASSOCIATED_WITH"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="extracted_relationships"
    )
    source_file = models.ForeignKey(
        UploadedFile, on_delete=models.CASCADE, related_name="extracted_relationships"
    )
    source_entity = models.ForeignKey(
        ExtractedEntity, on_delete=models.CASCADE, related_name="outgoing_relationships"
    )
    relationship_type = models.CharField(max_length=32, choices=RelationshipType.choices)
    target_entity = models.ForeignKey(
        ExtractedEntity, on_delete=models.CASCADE, related_name="incoming_relationships"
    )
    source_snippet = models.TextField(blank=True, default="")
    confidence_score = models.FloatField(default=0.8)
    extraction_method = models.CharField(
        max_length=16,
        choices=ExtractedEntity.ExtractionMethod.choices,
        default=ExtractedEntity.ExtractionMethod.HYBRID,
    )
    graph_sync_status = models.CharField(
        max_length=16, choices=GraphSyncStatus.choices, default=GraphSyncStatus.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "extracted_relationships"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "organization",
                    "source_entity",
                    "relationship_type",
                    "target_entity",
                    "source_file",
                ],
                name="uniq_extracted_relationship_per_file",
            )
        ]
        indexes = [
            models.Index(fields=["organization", "relationship_type"]),
            models.Index(fields=["organization", "graph_sync_status"]),
        ]

    def __str__(self) -> str:
        return f"{self.source_entity.normalized_value} -[{self.relationship_type}]-> {self.target_entity.normalized_value}"
