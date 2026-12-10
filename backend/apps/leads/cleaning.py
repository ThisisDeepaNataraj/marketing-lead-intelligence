import re
from typing import Optional
from email_validator import EmailNotValidError, validate_email
import phonenumbers
from rapidfuzz import fuzz
from apps.accounts.models import Organization
from apps.leads.models import DuplicateCandidate, Lead

COMPANY_SUFFIX_PATTERN = re.compile(
    r"\b(private\s+limited|pvt\.?\s*ltd\.?|limited|ltd\.?|inc\.?|incorporated|llc|llp|corp\.?|corporation|co\.?)\b",
    re.IGNORECASE,
)

LOCATION_ALIASES = {
    "bangalore": "Bengaluru",
    "madras": "Chennai",
    "bombay": "Mumbai",
    "calcutta": "Kolkata",
    "trivandrum": "Thiruvananthapuram",
    "nyc": "New York",
    "sf": "San Francisco",
    "la": "Los Angeles",
}


def normalize_person_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip()).lower()


def normalize_email_address(raw_email: str) -> tuple[str, bool]:
    email = (raw_email or "").strip().lower()
    if not email:
        return "", True
    try:
        info = validate_email(email, check_deliverability=False)
        return info.normalized.lower(), True
    except EmailNotValidError:
        return email, False


def normalize_phone_number(raw_phone: str, default_region: str = "IN") -> tuple[str, bool]:
    phone = (raw_phone or "").strip()
    if not phone:
        return "", True
    try:
        parsed = phonenumbers.parse(phone, default_region)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164), True
    except phonenumbers.NumberParseException:
        pass
    digits = re.sub(r"\D", "", phone)
    if len(digits) >= 8:
        return f"+{digits}" if phone.startswith("+") else digits, False
    return phone, False


def normalize_company_name(name: str) -> str:
    cleaned = COMPANY_SUFFIX_PATTERN.sub("", (name or "").strip())
    cleaned = re.sub(r"[^\w\s&\-]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def standardize_location(location: str) -> tuple[str, str]:
    raw = re.sub(r"\s+", " ", (location or "").strip())
    if not raw:
        return "", ""
    lowered = raw.lower()
    canonical = LOCATION_ALIASES.get(lowered, raw.title() if raw.islower() or raw.isupper() else raw)
    return canonical, canonical.lower()


def evaluate_and_record_duplicates(
    organization: Organization,
    candidate_lead: Lead,
) -> Optional[DuplicateCandidate]:
    """Check existing org leads for exact or uncertain duplicates.

    - Exact match on verified email or normalized phone marks candidate as duplicate.
    - Name-only or fuzzy matches NEVER auto-merge; they create a PENDING DuplicateCandidate
      for human review.
    """
    existing_qs = Lead.objects.filter(organization=organization, is_duplicate=False).exclude(
        id=candidate_lead.id
    )

    # 1. Exact email match
    if candidate_lead.email:
        match = existing_qs.filter(email=candidate_lead.email).first()
        if match:
            candidate_lead.is_duplicate = True
            candidate_lead.lead_status = Lead.LeadStatus.DUPLICATE
            candidate_lead.canonical_lead = match
            candidate_lead.save(update_fields=["is_duplicate", "lead_status", "canonical_lead"])
            dc, _ = DuplicateCandidate.objects.get_or_create(
                organization=organization,
                lead_a=match,
                lead_b=candidate_lead,
                defaults={
                    "match_reason": f"Exact email match ({candidate_lead.email})",
                    "similarity_score": 1.0,
                    "status": DuplicateCandidate.Status.MERGED,
                },
            )
            return dc

    # 2. Exact normalized phone match
    if candidate_lead.normalized_phone:
        match = existing_qs.filter(normalized_phone=candidate_lead.normalized_phone).first()
        if match:
            candidate_lead.is_duplicate = True
            candidate_lead.lead_status = Lead.LeadStatus.DUPLICATE
            candidate_lead.canonical_lead = match
            candidate_lead.save(update_fields=["is_duplicate", "lead_status", "canonical_lead"])
            dc, _ = DuplicateCandidate.objects.get_or_create(
                organization=organization,
                lead_a=match,
                lead_b=candidate_lead,
                defaults={
                    "match_reason": f"Exact normalized phone match ({candidate_lead.normalized_phone})",
                    "similarity_score": 0.98,
                    "status": DuplicateCandidate.Status.MERGED,
                },
            )
            return dc

    # 3. Uncertain name / company match -> NEVER auto-merge!
    if candidate_lead.normalized_name and candidate_lead.normalized_name != "unknown contact":
        for existing in existing_qs.select_related("company")[:250]:
            name_sim = fuzz.token_sort_ratio(
                candidate_lead.normalized_name, existing.normalized_name
            ) / 100.0
            if name_sim >= 0.88:
                same_company = (
                    candidate_lead.company_id is not None
                    and candidate_lead.company_id == existing.company_id
                )
                reason = (
                    "Matching name and company (unverified contact)"
                    if same_company
                    else "Similar person name without matching email/phone (needs human review)"
                )
                candidate_lead.needs_review = True
                candidate_lead.save(update_fields=["needs_review"])
                dc, _ = DuplicateCandidate.objects.get_or_create(
                    organization=organization,
                    lead_a=existing,
                    lead_b=candidate_lead,
                    defaults={
                        "match_reason": reason,
                        "similarity_score": round(name_sim, 3),
                        "status": DuplicateCandidate.Status.PENDING,
                    },
                )
                return dc

    return None
