import logging
import re
from typing import Any
from apps.ingestion.parsers import ParsedDocument
from .llm_provider import get_llm_provider
from .schemas import ExtractedLeadSchema

logger = logging.getLogger(__name__)

EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
PHONE_REGEX = re.compile(r"(?:\+?\d{1,3}[\s\-.]?)?(?:\(?\d{2,4}\)?[\s\-.]?)?\d{3,5}[\s\-.]?\d{4,5}")
DATE_REGEX = re.compile(
    r"\b(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4})\b",
    re.IGNORECASE,
)

KNOWN_SOURCES = [
    "LinkedIn",
    "Google Ads",
    "Meta Ads",
    "Facebook",
    "Instagram",
    "YouTube",
    "Webinar",
    "Referral",
    "Email Campaign",
    "Organic Search",
    "Trade Show",
    "Website",
    "Partner",
]

KNOWN_INDUSTRIES = [
    "FinTech",
    "Healthcare",
    "SaaS",
    "E-Commerce",
    "Manufacturing",
    "Logistics",
    "EdTech",
    "Retail",
    "Telecommunications",
    "Banking",
    "IT Services",
    "Real Estate",
]

_SPACY_NLP = None
_SPACY_LOAD_ATTEMPTED = False


def get_spacy_nlp():
    """Load spaCy English model when available; gracefully degrade if blocked or missing."""
    global _SPACY_NLP, _SPACY_LOAD_ATTEMPTED
    if _SPACY_LOAD_ATTEMPTED:
        return _SPACY_NLP
    _SPACY_LOAD_ATTEMPTED = True
    try:
        import spacy  # type: ignore

        _SPACY_NLP = spacy.load("en_core_web_sm")
    except Exception as exc:
        logger.warning("spaCy unavailable in current runtime (%s); using linguistic rule fallback.", exc)
        _SPACY_NLP = None
    return _SPACY_NLP


def _map_tabular_record(row: dict[str, Any]) -> ExtractedLeadSchema | None:
    lowered = {str(k).strip().lower().replace(" ", "_"): str(v).strip() for k, v in row.items() if str(v).strip()}
    if not lowered:
        return None

    def pick(*keys: str) -> str:
        for k in keys:
            for rk, rv in lowered.items():
                if k == rk or k in rk:
                    return rv
        return ""

    full_name = pick("full_name", "lead_name", "contact_name", "person", "name")
    email = pick("email", "email_address", "work_email")
    phone = pick("phone", "mobile", "contact_number", "telephone")
    company = pick("company_name", "company", "organization", "account")
    job_title = pick("job_title", "title", "role", "designation")
    location = pick("location", "city", "region")
    industry = pick("industry", "sector", "vertical")
    source = pick("marketing_source", "source", "channel", "origin")
    campaign = pick("campaign_name", "campaign")
    product_raw = pick("product", "products", "service", "interest", "product_interest")
    requirements = pick("requirements", "requirement", "notes", "summary", "description")
    status_raw = pick("lead_status", "status").upper()
    stage = pick("conversion_stage", "stage")
    interaction_date = pick("interaction_date", "date", "created_date") or None

    # Fallback regex scan across row text if email/phone embedded in notes
    joined = " | ".join(f"{k}: {v}" for k, v in row.items() if v)
    if not email:
        m = EMAIL_REGEX.search(joined)
        if m:
            email = m.group(0)
    if not phone:
        m = PHONE_REGEX.search(joined)
        if m and sum(c.isdigit() for c in m.group(0)) >= 8:
            phone = m.group(0).strip()

    if not any([full_name, email, phone, company]):
        return None

    products = [p.strip() for p in re.split(r"[,;/]", product_raw) if p.strip()] if product_raw else []
    valid_statuses = {"NEW", "CONTACTED", "QUALIFIED", "UNQUALIFIED", "CONVERTED", "DUPLICATE"}
    lead_status = status_raw if status_raw in valid_statuses else "NEW"

    conf = {
        "full_name": 0.95 if full_name else 0.3,
        "email": 0.98 if email and EMAIL_REGEX.fullmatch(email) else (0.4 if email else 0.2),
        "company_name": 0.92 if company else 0.4,
        "location": 0.9 if location else 0.4,
    }
    return ExtractedLeadSchema(
        full_name=full_name or "Unknown Contact",
        email=email,
        phone=phone,
        company_name=company,
        job_title=job_title,
        location=location,
        industry=industry,
        marketing_source=source,
        campaign_name=campaign,
        products_or_services=products,
        requirements_summary=requirements,
        lead_status=lead_status,
        conversion_stage=stage,
        interaction_date=interaction_date,
        source_snippet=joined[:500],
        extraction_method="PANDAS",
        field_confidence=conf,
    )


def _extract_from_prose_block(block: str, base_method: str = "SPACY") -> list[ExtractedLeadSchema]:
    text = block.strip()
    if not text:
        return []

    nlp = get_spacy_nlp()
    spacy_persons: list[str] = []
    spacy_orgs: list[str] = []
    spacy_locs: list[str] = []
    used_method = base_method

    if nlp is not None:
        doc = nlp(text)
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                spacy_persons.append(ent.text.strip())
            elif ent.label_ == "ORG":
                spacy_orgs.append(ent.text.strip())
            elif ent.label_ in ("GPE", "LOC"):
                spacy_locs.append(ent.text.strip())
    else:
        used_method = "HYBRID"

    # Regex contact details
    emails = EMAIL_REGEX.findall(text)
    phones = [p.strip() for p in PHONE_REGEX.findall(text) if sum(c.isdigit() for c in p) >= 8]
    dates = DATE_REGEX.findall(text)

    # Linguistic pattern extraction for structured clauses
    # e.g., "John works at ABC Technologies in Chennai."
    person_match = re.search(
        r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\s+(?:works?\s+at|is\s+(?:the|a|an)|from|at)\b",
        text,
    )
    works_at_match = re.search(
        r"\b(?:works?\s+at|employed\s+at|joined|from)\s+([A-Z][A-Za-z0-9&.\-]*(?:\s+[A-Z][A-Za-z0-9&.\-]*){0,4}?)(?=\s+(?:in|based|is|who|and|for|,|\.)|$)",
        text,
    )
    loc_match = re.search(
        r"\b(?:in|based\s+in|located\s+in|from)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)(?=[.,;\s]|$)",
        text,
    )
    title_match = re.search(
        r"\b(?:is\s+(?:the|a|an)\s+|as\s+)([A-Z][A-Za-z\s]{2,35}?)(?=\s+(?:at|in|of|who|with|,|\.)|$)",
        text,
    )
    interest_match = re.search(
        r"\b(?:interested\s+in|looking\s+for|evaluating|needs?|requested)\s+([A-Za-z0-9\s\-/+]{2,60}?)(?=\s+(?:and\s+discovered|through|via|from|for|to\s+improve)|\s*[.,;]|$)",
        text,
        flags=re.IGNORECASE,
    )
    campaign_match = re.search(
        r"\b(?:campaign|webinar|event)\s*[:\-]?\s*[\"']?([A-Za-z0-9\s\-]{3,50}?)[\"']?(?=[.,;\n]|$)",
        text,
        flags=re.IGNORECASE,
    )

    person_name = (spacy_persons[0] if spacy_persons else "") or (
        person_match.group(1).strip() if person_match else ""
    )
    company_name = (works_at_match.group(1).strip() if works_at_match else "") or (
        spacy_orgs[0] if spacy_orgs else ""
    )
    location = (loc_match.group(1).strip() if loc_match else "") or (
        spacy_locs[0] if spacy_locs else ""
    )

    # Guard against marketing source being misclassified as location
    for src in KNOWN_SOURCES:
        if location.lower() == src.lower():
            location = ""

    marketing_source = ""
    for src in KNOWN_SOURCES:
        if re.search(rf"\b{re.escape(src)}\b", text, flags=re.IGNORECASE):
            marketing_source = src
            break

    industry = ""
    for ind in KNOWN_INDUSTRIES:
        if re.search(rf"\b{re.escape(ind)}\b", text, flags=re.IGNORECASE):
            industry = ind
            break

    products: list[str] = []
    if interest_match:
        raw_prod = interest_match.group(1).strip()
        for part in re.split(r"\s*(?:,|and)\s*", raw_prod):
            cleaned_p = part.strip(" .")
            if cleaned_p and len(cleaned_p) > 1:
                products.append(cleaned_p)

    lead_status = "NEW"
    if re.search(r"\bqualified\b", text, flags=re.IGNORECASE):
        lead_status = "QUALIFIED"
    elif re.search(r"\bunqualified\b", text, flags=re.IGNORECASE):
        lead_status = "UNQUALIFIED"
    elif re.search(r"\bconverted\b", text, flags=re.IGNORECASE):
        lead_status = "CONVERTED"
    elif re.search(r"\bcontacted\b", text, flags=re.IGNORECASE):
        lead_status = "CONTACTED"

    # Key-value structured lines in TXT/DOCX/PDF (e.g., "Name: Priya | Email: ...")
    kv_pairs = {}
    for seg in text.split("|"):
        if ":" in seg:
            k, v = seg.split(":", 1)
            kv_pairs[k.strip().lower()] = v.strip()
    if kv_pairs.get("name") or kv_pairs.get("email"):
        mapped = _map_tabular_record(kv_pairs)
        if mapped:
            mapped.source_snippet = text[:500]
            mapped.extraction_method = used_method
            return [mapped]

    if not any([person_name, emails, phones, company_name]):
        return []

    field_conf = {
        "full_name": 0.85 if person_name else 0.35,
        "email": 0.98 if emails else 0.3,
        "phone": 0.92 if phones else 0.3,
        "company_name": 0.82 if company_name else 0.4,
        "location": 0.8 if location else 0.4,
    }
    return [
        ExtractedLeadSchema(
            full_name=person_name or "Unknown Contact",
            email=emails[0] if emails else "",
            phone=phones[0] if phones else "",
            company_name=company_name,
            job_title=title_match.group(1).strip() if title_match else "",
            location=location,
            industry=industry,
            marketing_source=marketing_source,
            campaign_name=campaign_match.group(1).strip() if campaign_match else "",
            products_or_services=products,
            requirements_summary=text[:400],
            lead_status=lead_status,
            interaction_date=dates[0] if dates else None,
            source_snippet=text[:500],
            extraction_method=used_method,
            field_confidence=field_conf,
        )
    ]


def extract_leads_hybrid(parsed: ParsedDocument) -> list[ExtractedLeadSchema]:
    """Run hybrid extraction (Pandas + Regex + spaCy + configurable LLM + Pydantic validation)."""
    extracted: list[ExtractedLeadSchema] = []

    if parsed.records:
        for row in parsed.records:
            lead = _map_tabular_record(row)
            if lead:
                extracted.append(lead)
        return extracted

    provider = get_llm_provider()
    for block in parsed.text_blocks:
        block_leads = _extract_from_prose_block(block, base_method=parsed.extraction_method)
        if provider.provider_name != "heuristic":
            llm_leads = provider.extract_leads_from_text(block)
            if llm_leads and not block_leads:
                block_leads = llm_leads
        extracted.extend(block_leads)

    return extracted
