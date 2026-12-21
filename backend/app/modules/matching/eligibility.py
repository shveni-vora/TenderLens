"""Conservative mandatory checks against scoped, validated tender evidence."""

from decimal import Decimal, InvalidOperation
import re
import unicodedata

from bson import Decimal128
from app.modules.insights.summarization import selected

MEETS = "meets_verified_requirements"
FAILS = "does_not_meet_requirements"
VERIFY = "requires_verification"
STATES = {
    "andhra pradesh", "arunachal pradesh", "assam", "bihar", "chhattisgarh", "delhi", "goa", "gujarat",
    "haryana", "himachal pradesh", "jharkhand", "karnataka", "kerala", "madhya pradesh", "maharashtra",
    "manipur", "meghalaya", "mizoram", "nagaland", "odisha", "punjab", "rajasthan", "sikkim",
    "tamil nadu", "telangana", "tripura", "uttar pradesh", "uttarakhand", "west bengal",
}
CERT = re.compile(r"\b(iso(?:\s*/\s*iec)?|iec)\s+(\d{4,6})(?::(\d{4}))?\b", re.I)
REGISTRATIONS = {
    "GST": r"\bgst(?:in| registration)?\b", "Udyam": r"\budyam\b",
    "EPFO": r"\bepfo\b", "ESIC": r"\besic\b", "FSSAI": r"\bfssai\b",
    "GeM": r"\bgem\b",
}
OTHER_KEYS = ("previous_project_experience", "technical_qualifications")
MANDATORY = re.compile(r"\b(?:must|shall|required to|mandatory|only eligible)\b", re.I)
COMPLEX = re.compile(r"\b(?:or|equivalent|exempt\w*|unless|except|waiv\w*|alternative)\b", re.I)
NEGATED = re.compile(r"\b(?:optional|not\s+(?:mandatory|required|needed))\b", re.I)
NOTICE_CLAUSE = re.compile(
    r"\b(?:intending\s+)?(?:bidders?|applicants?|suppliers?)\s+(?:must|shall|is required to|are required to)"
    r"\s+[^.!?]{10,230}[.!?]", re.I,
)


def text_key(value: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold()))


def decimal(value) -> Decimal | None:
    try:
        result = value.to_decimal() if isinstance(value, Decimal128) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return result if result.is_finite() and result >= 0 else None


def evidence(field):
    seen = set()
    result = []
    for candidate in (field or {}).get("candidates", []):
        for reference in candidate["evidence"]:
            key = (reference["source_url"], reference["page_number"], reference["excerpt"])
            if key not in seen:
                result.append(reference)
                seen.add(key)
    return result[:12]


def criterion(key, group, fields, business):
    field = fields.get(key)
    title = key.replace("_", " ").capitalize()
    if key == "required_experience_years":
        title = "Minimum years of experience"
    references = evidence(field)
    candidate = selected(field) if field else None

    def result(status, reason, required=None, reported=None, cited=None):
        return {"key": key, "label": title, "group": group, "status": status, "reason": reason,
                "required": required, "reported": reported, "evidence": references if cited is None else cited}

    if candidate is None:
        if field and field.get("status") == "conflict":
            return result(VERIFY, "Tender documents contain conflicting requirements.")
        if field and (field.get("status") == "needs_review" or field.get("review")):
            return result(VERIFY, "The requirement needs manual review.")
        return result(VERIFY, "No verified requirement was found in the available evidence.")
    source = candidate["evidence"]
    if candidate["validation_status"] == "not_applicable":
        return result(MEETS, "The tender explicitly marks this requirement as not applicable.", cited=source)
    value = candidate["normalized_value"]
    clause = candidate["original_value"]
    passage = " ".join(item["excerpt"] for item in source)
    if COMPLEX.search(passage) or NEGATED.search(passage):
        return result(VERIFY, "The clause contains alternatives, conditions or exemptions.", value, cited=source)

    if key in {"minimum_turnover", "required_experience_years"}:
        if key == "minimum_turnover":
            if value.get("currency") != "INR" or not re.search(r"\bannual\b", passage, re.I) or re.search(
                r"\b(?:average|last|preceding|previous|financial years?|consortium|similar|group turnover)\b", passage, re.I
            ):
                return result(VERIFY, "The tender uses a turnover basis that the profile does not establish.", value, cited=source)
            minimum, actual = decimal(value.get("amount")), decimal(business.get("annual_turnover_inr"))
            reported = {"currency": "INR", "amount": str(actual)} if actual is not None else None
        else:
            if value.get("unit") != "year" or re.search(
                r"\b(?:similar|relevant|specific|completed|projects?|sector|domain|specializ\w*)\b|"
                r"\byears?\s+(?:in|with|on)\b", passage, re.I
            ):
                return result(VERIFY, "The tender requires experience with a specific scope or basis.", value, cited=source)
            minimum, actual = decimal(value.get("value")), decimal(business.get("experience_years"))
            reported = {"unit": "year", "value": str(actual)} if actual is not None else None
        if minimum is None or actual is None:
            return result(VERIFY, "A comparable value is missing from the tender evidence or business profile.",
                          value, reported, source)
        if actual < minimum:
            return result(FAILS, "The value declared in the profile is below the tender minimum.", value, reported, source)
        return result(MEETS, "The value declared in the profile reaches the tender minimum.", value, reported, source)

    if key == "mandatory_certifications":
        requirements = {certificate_id(match) for match in CERT.finditer(clause)}
        remainder = CERT.sub("", clause)
        if not requirements or re.search(r"\b(?:valid|current|accredit\w*|scope|issued|certifying|cmmi|bis)\b", remainder, re.I):
            return result(VERIFY, "Certificate identity, validity, scope or issuer needs a document check.", value, cited=source)
        recorded = {certificate_id(match) for item in business.get("certifications", []) for match in CERT.finditer(item)}
        matched = [label for label in sorted(requirements) if label in recorded or (
            ":" not in label and any(item.startswith(f"{label}:") for item in recorded)
        )]
        if len(matched) != len(requirements):
            return result(VERIFY, "The profile does not declare every required certificate.", value, matched, source)
        return result(MEETS, "The profile declares every identifiable required certificate.", value, matched, source)

    if key == "registration_requirements":
        required = [label for label, pattern in REGISTRATIONS.items() if re.search(pattern, clause, re.I)]
        remainder = clause
        for label in required:
            remainder = re.sub(REGISTRATIONS[label], "", remainder, flags=re.I)
        if not required or re.search(r"\b(?:valid|current|renew\w*|local|shop|udyog|pan|dsc|license|licence|permit)\b", remainder, re.I):
            return result(VERIFY, "One or more registrations or their validity need a document check.", value, cited=source)
        if business.get("registration_status") == "unregistered":
            return result(FAILS, "The business declares it is unregistered.", value, "unregistered", source)
        declared = business.get("other_registration") or ""
        matched = [label for label in required if re.search(REGISTRATIONS[label], declared, re.I)]
        if len(matched) != len(required):
            return result(VERIFY, "The profile does not declare every named registration.", value, matched, source)
        return result(MEETS, "The profile declares the named registrations.", value, matched, source)

    if key == "geographical_restrictions":
        state = re.fullmatch(
            r"(?:only (?:bidders|businesses) (?:operating|based) in|"
            r"(?:bidders )?must operate in|(?:operating )?location restricted to)\s+(.+?)[.!]?",
            clause.strip(), re.I,
        )
        if not state:
            return result(VERIFY, "This location rule needs manual verification of the required business presence.",
                          value, cited=source)
        place = text_key(state[1])
        declared = business.get("locations") or []
        locations = {text_key(item) for item in declared}
        if place in locations:
            return result(MEETS, "The business declares an operating location in the named area.", value, declared, source)
        if place in STATES and locations and locations <= STATES:
            return result(FAILS, "The named state is outside the business's declared operating states.", value, declared, source)
        return result(VERIFY, "Operating locations are missing or not stated at a comparable geographic level.",
                      value, declared, source)

    return result(VERIFY, "The profile cannot verify this tender-specific mandatory requirement.", value, cited=source)


def certificate_id(match):
    name = re.sub(r"\s+", "", match[1]).upper()
    suffix = f":{match[3]}" if match[3] else ""
    return f"{name} {match[2]}{suffix}"


def other_source_clauses(db, source_inputs):
    """Find a bounded set of explicit bidder obligations in current usable pages."""
    from bson import ObjectId

    pairs = {(entry["document_id"], entry["extraction_id"]): entry["source_url"]
             for entry in source_inputs if entry.get("document_id") and entry.get("extraction_id")}
    if not pairs:
        return []
    selectors = [{"document_id": ObjectId(doc), "extraction_id": ObjectId(generation)}
                 for doc, generation in pairs]
    pages = db.document_pages.find(
        {"$or": selectors, "has_text": True},
        {"text": 1, "document_id": 1, "extraction_id": 1, "page_number": 1},
    ).sort([("page_number", 1), ("document_id", 1)]).limit(18)
    result = []
    seen = set()
    for page in pages:
        passage = " ".join(page["text"][:5000].split())
        for match in NOTICE_CLAUSE.finditer(passage):
            excerpt = match[0]
            prefix = passage[max(0, match.start() - 30):match.start()]
            if re.search(r"\b(?:successful|selected|awarded)\s+$", prefix, re.I) or NEGATED.search(excerpt):
                continue
            if excerpt.casefold() in seen:
                continue
            seen.add(excerpt.casefold())
            source_url = pairs[(str(page["document_id"]), str(page["extraction_id"]))]
            result.append({"document_ref": page["document_id"], "page_number": page["page_number"],
                           "source_url": source_url, "excerpt": excerpt})
            if len(result) >= 5:
                return result
    return result


def evaluate_eligibility(fields, business, incomplete, notice_clauses=()):
    checks = [
        criterion(key, "mandatory", fields, business) for key in (
            "minimum_turnover", "required_experience_years", "mandatory_certifications",
            "registration_requirements", "geographical_restrictions",
        )
    ]
    checks.extend(criterion(key, "other_mandatory", fields, business) for key in OTHER_KEYS)
    for key in ("scope_of_work", "product_specifications", "service_requirements", "delivery_requirements"):
        field = fields.get(key)
        if field and any(MANDATORY.search(ref["excerpt"]) for ref in evidence(field)):
            # A qualitative obligation cannot be verified by overlap with business keywords.
            result = criterion(key, "other_mandatory", fields, business)
            if result["status"] != MEETS:
                checks.append(result)
    if notice_clauses:
        checks.append({"key": "bidder_obligations", "label": "Other stated bidder obligations",
                       "group": "other_mandatory", "status": VERIFY,
                       "reason": "The notice states additional obligations that the profile cannot verify.",
                       "required": None, "reported": None, "evidence": list(notice_clauses)})
    if incomplete:
        checks.append({"key": "document_coverage", "label": "Document coverage", "group": "coverage",
                       "status": VERIFY, "reason": "Some tender evidence is unavailable or requires review.",
                       "required": None, "reported": None, "evidence": []})
    states = {item["status"] for item in checks}
    status = FAILS if FAILS in states else VERIFY if VERIFY in states else MEETS
    return {"status": status, "checks": checks,
            "missing_requirements": [item["label"] for item in checks if item["status"] == VERIFY],
            "eligibility_concerns": [item["label"] for item in checks if item["status"] == FAILS]}
