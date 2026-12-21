"""Evidence-only templates and bounded ranking of complete source passages."""

from collections import Counter
from decimal import Decimal
import re

SUMMARIZER_VERSION = "extractive-v1"

GROUPS = {
    "financial_requirements": ("estimated_tender_value", "earnest_money_deposit", "tender_document_fee",
                               "performance_security", "payment_terms", "turnover_requirements"),
    "eligibility": ("required_experience_years", "minimum_turnover", "mandatory_certifications",
                    "registration_requirements", "msme_exemptions", "previous_project_experience",
                    "geographical_restrictions"),
    "technical_requirements": ("product_specifications", "service_requirements", "quantity",
                               "scope_of_work", "delivery_requirements", "technical_qualifications"),
    "important_deadlines": ("publication_date", "pre_bid_meeting_date", "submission_deadline",
                            "bid_opening_date", "contract_duration"),
}
LABELS = {
    "estimated_tender_value": "Estimated tender value", "earnest_money_deposit": "Earnest money deposit",
    "tender_document_fee": "Tender document fee", "required_experience_years": "Required experience",
    "msme_exemptions": "MSME exemptions",
    "pre_bid_meeting_date": "Pre-bid meeting",
}

CONDITIONS = re.compile(
    r"\b(?:liquidated damages|penalt(?:y|ies)|forfeit(?:ure|ed)?|disqualif\w*|"
    r"reject(?:ed|ion)?|termination|blacklist\w*|non[- ]refundable|"
    r"at (?:the )?(?:bidder|contractor)[’']s (?:own )?(?:risk|cost))\b", re.I,
)
SENSITIVE = re.compile(
    r"₹|\b(?:inr|rupees|rs\.?|emd|earnest money|tender fee|bid security|"
    r"turnover|net worth|eligib\w*|qualif\w*|certificat\w*|registration|msme|"
    r"experience|bid opening|submission|deadline|pre[- ]bid|performance security|"
    r"payment|delivery|duration|quantit\w*)\b|\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b", re.I,
)
TOPICS = re.compile(r"\b(?:supply|install\w*|mainten\w*|construct\w*|assess\w*|scope|service|work|project|facility)\b", re.I)
TOKEN = re.compile(r"[a-z]{4,}")


def selected(field: dict) -> dict | None:
    review = field.get("review") or {}
    if review.get("action") in {"reject", "requires_review"}:
        return None
    if review.get("action") == "accept_candidate":
        candidate_id = review.get("candidate_id")
    elif field["status"] in {"found", "not_applicable"}:
        candidate_id = field.get("selected_candidate_id")
    else:
        return None
    candidate = next((item for item in field["candidates"]
                      if item["candidate_id"] == candidate_id
                      and item["validation_status"] in {"found", "not_applicable"} and item["evidence"]), None)
    if candidate and review.get("action") != "accept_candidate":
        value = candidate.get("normalized_value") or {}
        if re.search(r"\b(?:and|or|of|the|with|to|as|shall|must|will)$", value.get("text", ""), re.I):
            return None
    return candidate


def display(value: dict) -> str:
    if "amount" in value:
        return f"{value['currency']} {Decimal(value['amount']):,.2f}"
    if "rate_percent" in value:
        return f"{value['rate_percent']}% of {value['basis']}"
    if "date" in value:
        return value["date"] + (f" at {value['time']}" if value.get("time") else "")
    if "unit" in value:
        amount, unit = value["value"], value["unit"]
        if unit in {"day", "week", "month", "year", "unit", "piece", "set", "litre", "tonne"} and Decimal(amount) != 1:
            unit += "s"
        return " ".join(part for part in (amount, unit) if part)
    return value["text"]


def format_field(field: dict, candidate: dict) -> dict:
    label = LABELS.get(field["key"], field["key"].replace("_", " ").capitalize())
    is_inapplicable = candidate["validation_status"] == "not_applicable"
    value = candidate["normalized_value"]
    return {
        "field": field["key"],
        "text": f"{label}: {candidate['original_value'] if is_inapplicable else display(value)}",
        "normalized_value": value,
        "evidence": candidate["evidence"],
        "method": "reviewed_field" if (field.get("review") or {}).get("action") == "accept_candidate" else "validated_rule_field",
    }


def extractive_claim(item) -> dict:
    return {"text": item.text, "evidence": [item.citation()], "method": "source_excerpt"}


def comparison_text(text: str) -> str:
    return text.strip(" \"'“”‘’.!?").casefold()


def rank(items, *, conditions=False, omit=()):
    eligible = []
    seen = set()
    for item in items:
        canonical = comparison_text(item.text)
        if item.role not in {"prose", "scope", "sentence"} or item.document_id is None or canonical in seen:
            continue
        if any(value in canonical for value in omit):
            continue
        if conditions:
            # A quotation must carry the whole source passage, including its qualifiers.
            if item.role == "sentence" or not CONDITIONS.search(item.text):
                continue
            if not re.match(r"^[\"“'‘(]*(?:\w+[.)]\s*)?[A-Z]", item.text):
                continue
            # Leave amounts and numeric thresholds to validated fields.
            if re.search(r"\d", item.text):
                continue
        elif not TOPICS.search(item.text) or SENSITIVE.search(item.text) or CONDITIONS.search(item.text):
            continue
        eligible.append(item)
        seen.add(canonical)
    weights = Counter(token for item in eligible for token in set(TOKEN.findall(item.text.casefold())) if TOPICS.fullmatch(token))
    def score(item):
        tokens = set(TOKEN.findall(item.text.casefold()))
        return (4 if item.role == "scope" else 0) + (2 if item.section else 0) + sum(
            min(weights[token], 3) for token in tokens
        )
    return sorted(eligible, key=score, reverse=True)[:3]


def summarize(items, fields: list[dict], incomplete: bool) -> dict:
    facts = {}
    unresolved = {}
    omitted = []
    for field in fields:
        candidate = selected(field)
        if candidate:
            facts[field["key"]] = format_field(field, candidate)
        else:
            review = field.get("review") or {}
            unresolved[field["key"]] = review.get("action") or (
                "needs_review" if field["status"] == "found" else field["status"]
            )
            if field["status"] in {"conflict", "needs_review"} or review:
                omitted.extend(" ".join(ref["excerpt"].casefold().split()) for option in field["candidates"]
                               for ref in option.get("evidence", []) if ref.get("excerpt"))
    title = next((item for item in items if item.role == "title" and len(item.text) <= 320), None)
    title_claim = [extractive_claim(title)] if title else []
    details = {"detailed_overview": title_claim + [extractive_claim(item) for item in rank(items, omit=omitted)
                                                   if title is None or comparison_text(item.text) != comparison_text(title.text)]}
    details.update({group: [facts[key] for key in keys if key in facts] for group, keys in GROUPS.items()})
    details["key_conditions_and_risks"] = [extractive_claim(item) for item in rank(items, conditions=True, omit=omitted)]
    card = title_claim + [facts[key] for key in ("estimated_tender_value", "submission_deadline") if key in facts]
    return {
        "automatically_generated": True, "label": "Automatically generated summary",
        "short_tender_card": card, **details, "unresolved_fields": unresolved,
        "incomplete_evidence": incomplete,
    }
