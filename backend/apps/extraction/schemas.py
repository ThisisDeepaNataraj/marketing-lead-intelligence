from typing import Literal, Optional
from pydantic import BaseModel, Field

EntityTypeLiteral = Literal[
    "PERSON",
    "ORGANIZATION",
    "LOCATION",
    "PRODUCT",
    "INDUSTRY",
    "CAMPAIGN",
    "MARKETING_SOURCE",
    "JOB_TITLE",
]

RelationshipTypeLiteral = Literal[
    "WORKS_AT",
    "LOCATED_IN",
    "INTERESTED_IN",
    "ACQUIRED_THROUGH",
    "BELONGS_TO",
    "GENERATED_BY",
    "RESPONDED_TO",
    "ASSOCIATED_WITH",
]


class ExtractedLeadSchema(BaseModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    company_name: str = ""
    job_title: str = ""
    location: str = ""
    industry: str = ""
    marketing_source: str = ""
    campaign_name: str = ""
    products_or_services: list[str] = Field(default_factory=list)
    requirements_summary: str = ""
    lead_status: str = "NEW"
    conversion_stage: str = ""
    interaction_date: Optional[str] = None
    source_snippet: str = ""
    extraction_method: str = "HYBRID"
    field_confidence: dict[str, float] = Field(default_factory=dict)


class ExtractedEntitySchema(BaseModel):
    entity_type: EntityTypeLiteral
    raw_value: str
    normalized_value: str
    source_snippet: str = ""
    confidence_score: float = Field(default=0.8, ge=0.0, le=1.0)
    extraction_method: str = "HYBRID"


class ExtractedRelationshipSchema(BaseModel):
    source_type: EntityTypeLiteral
    source_value: str
    relationship_type: RelationshipTypeLiteral
    target_type: EntityTypeLiteral
    target_value: str
    source_snippet: str = ""
    confidence_score: float = Field(default=0.8, ge=0.0, le=1.0)
    extraction_method: str = "HYBRID"


class ExtractionBundleSchema(BaseModel):
    leads: list[ExtractedLeadSchema] = Field(default_factory=list)
    entities: list[ExtractedEntitySchema] = Field(default_factory=list)
    relationships: list[ExtractedRelationshipSchema] = Field(default_factory=list)


class SearchIntentSchema(BaseModel):
    target: Literal["leads", "companies", "graph"] = "leads"
    person_name: Optional[str] = None
    company_name: Optional[str] = None
    location: Optional[str] = None
    industry: Optional[str] = None
    product: Optional[str] = None
    marketing_source: Optional[str] = None
    campaign: Optional[str] = None
    lead_status: Optional[str] = None
    free_text: Optional[str] = None


class AIInsightItemSchema(BaseModel):
    category: str
    title: str
    observed_evidence: str
    observed_metrics: dict
    ai_interpretation: str
    recommended_action: str
    confidence_note: str = "Derived strictly from recorded organization database metrics."
