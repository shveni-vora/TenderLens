"""Multi-label classification using explicit, auditable phrase dictionaries."""

import re
from dataclasses import dataclass

CLASSIFIER_VERSION = "dictionary-v1"

INDUSTRIES = {
    "Information Technology": ("computer items", "it hardware", "software development", "software licensing", "computer network", "cybersecurity", "cloud hosting", "toner refilling", "computer equipment", "information technology"),
    "Artificial Intelligence and Automation": ("artificial intelligence", "machine learning", "robotic process automation", "industrial automation", "computer vision", "robotics"),
    "Construction and Infrastructure": ("fire fighting facility", "civil works", "construction", "structural works", "road works", "building works", "infrastructure", "turnkey basis", "bridge works"),
    "Healthcare and Pharmaceuticals": ("medical equipment", "medical supplies", "pharmaceutical", "pharmaceuticals", "hospital services", "diagnostic kits", "vaccines", "healthcare"),
    "Agriculture": ("agricultural equipment", "agriculture", "farm machinery", "irrigation equipment", "fertiliser", "fertilizer", "seed supply", "crop protection"),
    "Manufacturing": ("manufacturing", "industrial machinery", "machine tools", "fabrication", "machining", "production line"),
    "Electrical and Electronics": ("electrical works", "electrical equipment", "electronic components", "switchgear", "transformers", "electrical panels", "power cables", "led lighting"),
    "Transportation and Logistics": ("freight", "transportation services", "logistics", "cargo handling", "vehicle hire", "warehouse operations", "passenger transport"),
    "Education": ("educational services", "school supplies", "teaching services", "curriculum", "classroom equipment", "student training"),
    "Energy": ("solar power", "solar panels", "renewable energy", "wind power", "power generation", "energy storage", "solar photovoltaic", "hydropower"),
    "Food and Beverages": ("food supplies", "catering", "food and beverages", "meal preparation", "drinking water supply", "processed foods"),
    "Professional Services": ("technical agency", "consulting", "consultancy", "professional services", "audit services", "legal services", "feasibility study", "assessment of carbon credit"),
    "Security Services": ("security guards", "security services", "guarding services", "watch and ward", "manned guarding"),
    "Textile": ("textile", "textiles", "fabric supply", "uniforms", "garments", "woven fabric"),
    "Other": ("miscellaneous goods", "miscellaneous services", "general office supplies"),
}

PRODUCTS = {
    "IT equipment and consumables": ("computer items", "it hardware", "computer equipment", "printer cartridges", "toner cartridge"),
    "Medical equipment and supplies": ("medical equipment", "diagnostic kits", "medical supplies"),
    "Pharmaceuticals": ("pharmaceuticals", "vaccines", "medicines"),
    "Agricultural inputs and equipment": ("seed supply", "farm machinery", "fertiliser", "fertilizer"),
    "Industrial machinery and components": ("industrial machinery", "machine tools", "industrial components"),
    "Electrical equipment": ("switchgear", "transformers", "electrical panels", "power cables"),
    "Solar and energy equipment": ("solar panels", "energy storage", "solar photovoltaic"),
    "Food and beverages": ("food supplies", "processed foods", "food and beverages"),
    "Textiles and uniforms": ("fabric supply", "uniforms", "garments", "woven fabric"),
    "Construction materials": ("construction materials", "cement supply", "structural steel supply"),
    "Classroom equipment": ("classroom equipment", "school supplies"),
}

SERVICES = {
    "IT support and maintenance": ("toner refilling", "it support", "computer maintenance", "network maintenance"),
    "Software and automation services": ("software development", "industrial automation services", "robotic process automation"),
    "Construction and installation": ("fire fighting facility", "civil works", "construction works", "turnkey basis", "installation services"),
    "Consulting and assessment": ("technical agency", "consulting", "consultancy", "assessment of carbon credit", "feasibility study"),
    "Transport and logistics services": ("freight", "logistics services", "cargo handling", "vehicle hire"),
    "Security and guarding": ("security guards", "guarding services", "watch and ward"),
    "Training and education": ("teaching services", "student training", "educational services"),
    "Catering services": ("catering", "meal preparation"),
    "Healthcare services": ("hospital services", "diagnostic services"),
}

TYPES = {"Goods": ("goods", "supply of goods"), "Services": ("services", "consultancy", "non-consultancy services"),
         "Works": ("works", "civil works", "construction works")}
STRONG = {"title", "scope", "category", "technical"}
UNKNOWN = "Unclassified"


@dataclass(frozen=True)
class Label:
    label: str
    evidence: list[dict]
    matched_terms: list[str]
    method: str

    def as_dict(self):
        return {"label": self.label, "evidence": self.evidence, "matched_terms": self.matched_terms, "method": self.method}


def unknown() -> Label:
    return Label(UNKNOWN, [], [], "insufficient_evidence")


def compile_terms(dictionary):
    return {
        label: [(term, re.compile(r"(?<!\w)" + r"[\s\-]+".join(map(re.escape, term.split())) + r"(?!\w)", re.I))
                for term in terms]
        for label, terms in dictionary.items()
    }


DICTIONARIES = tuple(compile_terms(dictionary) for dictionary in (INDUSTRIES, PRODUCTS, SERVICES))


def classify_keywords(items, dictionary):
    labels = []
    for label, patterns in dictionary.items():
        hits = {}
        for term, pattern in patterns:
            eligible = [item for item in items if item.role in STRONG and pattern.search(item.text)]
            if eligible:
                # Prefer a cited page over equivalent registry metadata.
                hits[term] = next((item for item in eligible if item.document_id is not None), eligible[0])
        if hits:
            cites = []
            for item in hits.values():
                citation = item.citation()
                if citation not in cites:
                    cites.append(citation)
            labels.append(Label(label, cites[:8], list(hits), "dictionary"))
    return labels or [unknown()]


def explicit_values(items, role):
    values = {}
    for item in sorted(items, key=lambda fragment: fragment.document_id is None):
        if item.role == role and len(item.text) <= 150 and item.text.casefold() not in {
            "n/a", "-", "none", "not available", "not applicable", "nil", "na", "unknown", "unclassified",
        }:
            result = values.setdefault(item.text.casefold(), Label(item.text, [], [], "explicit_field"))
            citation = item.citation()
            if citation not in result.evidence and len(result.evidence) < 8:
                result.evidence.append(citation)
    return list(values.values()) or [unknown()]


def procurement_types(items):
    typed = {}
    by_term = {term: label for label, terms in TYPES.items() for term in terms}
    for item in items:
        if item.role not in {"procurement_type", "category"}:
            continue
        text = item.text.casefold().rstrip(".")
        terms = [text] if text in by_term else re.split(r"\s*(?:\band\b|[&,/])\s*", text)
        if terms and all(term in by_term for term in terms):
            for term in terms:
                typed.setdefault(by_term[term], []).append(item.citation())
    labels = [Label(label, citations[:8], [], "explicit_field") for label, citations in typed.items()]
    if labels:
        return labels
    for item in items:
        if item.role not in {"title", "scope"}:
            continue
        rules = {
            "Goods": r"\b(?:supply|purchase|procurement)\s+of\s+(?:computer|goods|equipment|materials|medical supplies)\b",
            "Services": r"\b(?:selection|engagement|appointment)\s+of\s+(?:a\s+)?(?:technical agency|consultant|service provider)\b",
            "Works": r"\b(?:construction of|civil works|turnkey basis)\b",
        }
        for label, pattern in rules.items():
            if re.search(pattern, item.text, re.I) and not any(existing.label == label for existing in labels):
                labels.append(Label(label, [item.citation()], [], "scope_rule"))
    return labels or [unknown()]


def classify(items) -> dict:
    result = {key: classify_keywords(items, dictionary) for key, dictionary in
              zip(("industries", "product_categories", "service_categories"), DICTIONARIES)}
    result.update(locations=explicit_values(items, "location"),
                  government_departments=explicit_values(items, "department"),
                  procurement_types=procurement_types(items))
    return {key: [label.as_dict() for label in labels] for key, labels in result.items()}
