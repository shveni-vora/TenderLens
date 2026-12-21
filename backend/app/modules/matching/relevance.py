"""Configurable lexical relevance scoring, independent of eligibility."""

from decimal import Decimal, ROUND_HALF_UP

from app.modules.insights.summarization import selected
from app.modules.matching.eligibility import decimal, text_key

STOP = set("the and for with from services service supply supplies tender government limited procurement and work works"
           " of within throughout into this that including required requirement provision business company india".split())
ALIASES = {"it": "information technology", "ict": "information technology", "ai": "artificial intelligence",
           "civil engineering": "construction infrastructure", "fire protection": "fire fighting",
           "consultancy": "consulting", "computers": "computer", "electronics": "electronic"}


def terms(value: str) -> set[str]:
    clean = text_key(value)
    clean = ALIASES.get(clean, clean)
    return {token for word in clean.split() if not word.isdecimal()
            for token in ALIASES.get(word, word).split() if token not in STOP}


def words(values: list[str]) -> set[str]:
    result = set()
    for value in values:
        result.update(terms(value))
    return result


def phrases(fields, keys):
    output = []
    for key in keys:
        candidate = selected(fields[key]) if key in fields else None
        value = candidate.get("normalized_value") if candidate else None
        if value and value.get("text"):
            output.append(value["text"])
    return output


def labels(classification, key):
    return [item["label"] for item in classification.get(key, []) if item["label"] != "Unclassified"]


def overlap(capabilities, searchable):
    matches = []
    best = Decimal(0)
    for capability in capabilities:
        tokens = terms(capability)
        hits = tokens & searchable
        if hits:
            best = max(best, Decimal(len(hits)) / len(tokens))
            matches.append({"capability": capability, "matched_terms": sorted(hits)})
    return best, matches[:10]


def locations(values):
    return {text_key(part) for value in values for part in value.split(",") if part.strip()}


def tender_value(snapshot, fields):
    field = fields.get("estimated_tender_value")
    if field:
        candidate = selected(field)
        if candidate:
            value = candidate["normalized_value"]
            return decimal(value.get("amount")) if value and value.get("currency") == "INR" else None
        if field["status"] != "missing" or field.get("review"):
            return None
    return decimal(snapshot.get("estimated_value"))


def calculate(business, snapshot, fields, classification, weights):
    results = []
    capabilities = []
    reasons = []

    def credit(key, fraction, reason, matches=()):
        points = (Decimal(weights[key]) * fraction).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        results.append({"key": key, "weight": weights[key], "points": float(points), "reason": reason})
        if points:
            reasons.append(reason)
        capabilities.extend({"dimension": key, **item} for item in matches)
        return points

    title = [snapshot["title"]] if snapshot.get("title") else []
    category = [snapshot["category"]] if snapshot.get("category") else []
    industry = business.get("industry")
    industry_inputs = [industry] if industry else []
    industry_labels = labels(classification, "industries")
    industry_terms = words(industry_labels + category)
    points, matched = overlap(industry_inputs, industry_terms)
    total = credit("industry", points, "Industry keywords overlap with tender categories." if matched else (
        "No industry was supplied." if not industry_inputs else "No supported industry overlap was found."
    ), matched)

    products = business.get("products", []) + business.get("services", [])
    catalogue_text = title + labels(classification, "product_categories") + labels(classification, "service_categories")
    catalogue_text += phrases(fields, ("product_specifications", "service_requirements", "scope_of_work"))
    points, matched = overlap(products, words(catalogue_text))
    total += credit("product_service", points, "Product or service keywords overlap with the tender." if matched else (
        "Products and services were not supplied." if not products else "No supported product or service overlap was found."
    ), matched)

    technical = business.get("technical_capabilities", [])
    # General title keywords alone do not establish technical compatibility.
    specification = phrases(fields, ("technical_qualifications", "product_specifications",
                                      "service_requirements", "scope_of_work", "delivery_requirements"))
    points, matched = overlap(technical, words(specification))
    total += credit("technical", points, "Technical keywords overlap with validated tender text." if matched else (
        "Technical capabilities were not supplied." if not technical else "No validated technical overlap was found."
    ), matched)

    preferred = locations(business.get("preferred_locations", []))
    tender_places = locations(labels(classification, "locations") + ([snapshot["location"]] if snapshot.get("location") else []))
    shared = preferred & tender_places
    total += credit("geography", Decimal(bool(shared)), "A tender location matches a preferred location." if shared else (
        "Location preferences or tender location are missing." if not preferred or not tender_places
        else "The tender location did not match a stated preference."
    ))

    lower = decimal(business.get("preferred_tender_min_inr"))
    upper = decimal(business.get("preferred_tender_max_inr"))
    amount = tender_value(snapshot, fields)
    usable = amount is not None and (lower is not None or upper is not None)
    within = usable and (lower is None or lower <= amount) and (upper is None or amount <= upper)
    total += credit("tender_value", Decimal(within), "The tender value is within the stated preference." if within else (
        "A usable tender value or value preference is missing." if not usable else "The tender value is outside the stated preference."
    ))
    return {"score": float(total), "breakdown": results, "matching_capabilities": capabilities,
            "reasons": reasons, "meaning": "Weighted profile relevance. It does not estimate the likelihood of winning."}
