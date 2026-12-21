"""Extract evidence-backed fields from normalized PDF pages and detected tables."""

from dataclasses import dataclass
from hashlib import sha256
import json
import re

from app.modules.intelligence.normalization import NA, normalize
from app.modules.intelligence.rules import COMPOUND, RULES

MAX_CANDIDATES = 20
EXEMPTION = re.compile(
    r"^(?=.{15,500}$)(?=.*\b(?:msmes?|mses?|udyam)\b)(?=.*\b(?:exempt\w*|relaxation)\b).*$", re.I,
)


@dataclass(frozen=True)
class EvidencePage:
    document_id: object
    source_url: str
    page_number: int
    text: str
    tables: tuple[dict, ...] = ()
    headings: tuple[dict, ...] = ()


def locate(page: EvidencePage):
    for table in page.tables:
        for row in table.get("rows", []):
            cells = [" ".join(cell.split()) for cell in row if cell and cell.strip()]
            if len(cells) > 2 and cells[0].rstrip(".").isdigit():
                cells.pop(0)
            if len(cells) == 2:
                yield cells[0], cells[1], " | ".join(cells), "table_label"
    lines = [line.strip() for line in page.text.splitlines()]
    heading_lines = {marker["line_number"] for marker in page.headings}
    for index, line in enumerate(lines):
        if not line:
            continue
        yield line, None, line, "inline_label"
        if index + 1 < len(lines):
            end = index + 1
            while end < min(index + 3, len(lines)) and not lines[end]:
                end += 1
            if end < min(index + 3, len(lines)) and lines[end]:
                following = lines[end]
                if not any(pattern.fullmatch(following) for pattern in COMPOUND.values()):
                    method = "section_label" if index + 1 in heading_lines else "adjacent_label"
                    yield line, following, f"{line}\n{following}", method


def extract(pages: list[EvidencePage], *, incomplete_evidence: bool = False) -> list[dict]:
    by_field = {rule.key: {} for rule in RULES}
    capped = set()
    for page in pages:
        for label, adjacent, support, method in locate(page):
            for rule in RULES:
                match = COMPOUND[rule.key].fullmatch(label)
                if not match:
                    if rule.key == "msme_exemptions" and adjacent is None and EXEMPTION.fullmatch(label):
                        capture(by_field[rule.key], capped, rule, page, label, label, label, "context_clause")
                    continue
                inline = (match["value"] or "").strip()
                if adjacent and inline:
                    continue
                value = inline or adjacent
                if not value:
                    continue
                capture(by_field[rule.key], capped, rule, page, match["label"] + (match["unit"] or ""),
                        value, support, method)

    fields = [resolve(rule, list(by_field[rule.key].values()), rule.key in capped, incomplete_evidence) for rule in RULES]
    validate_dates(fields)
    return fields


def capture(candidates, capped, rule, page, label, value, support, method):
    not_applicable = bool(NA.fullmatch(value)) and rule.key != "msme_exemptions"
    normalized = None if not_applicable or len(value) > 800 else normalize(value, rule.kind, label)
    state = "not_applicable" if not_applicable else ("found" if normalized is not None else "needs_review")
    strength = "low" if state == "needs_review" else (
        "high" if method in {"table_label", "inline_label"} and rule.kind != "text" else "medium"
    )
    # A repeated header or a table and text copy of the same value should not inflate confidence.
    identity = (str(page.document_id), page.page_number,
                json.dumps(normalized, sort_keys=True) if state == "found" else value.casefold(), state)
    if identity in candidates:
        return
    if len(candidates) >= MAX_CANDIDATES:
        capped.add(rule.key)
        return
    candidates[identity] = {
        "candidate_id": sha256(repr((rule.key, identity)).encode("utf-8")).hexdigest()[:24],
        "original_value": value[:800],
        "normalized_value": normalized,
        "value": normalized,
        "extraction_method": method,
        "confidence_indicator": strength,
        "validation_status": state,
        "evidence": [{
            "document_ref": page.document_id,
            "source_url": page.source_url,
            "page_number": page.page_number,
            "excerpt": support[:1200],
        }],
    }


def resolve(rule, candidates, capped, incomplete):
    found = [item for item in candidates if item["validation_status"] == "found"]
    absent = [item for item in candidates if item["validation_status"] == "not_applicable"]
    undecidable = [item for item in candidates if item["validation_status"] == "needs_review"]
    distinct = {
        json.dumps(item["normalized_value"], sort_keys=True, ensure_ascii=False).casefold() for item in found
    }
    if rule.kind == "date" and len(distinct) > 1:
        # A date-only reference can corroborate a more precise time on the same calendar day.
        days = {item["normalized_value"]["date"] for item in found}
        precise = {item["normalized_value"]["time"] for item in found if "time" in item["normalized_value"]}
        if len(days) == 1 and len(precise) == 1:
            found = [item for item in found if "time" in item["normalized_value"]]
            distinct = {json.dumps(found[0]["normalized_value"], sort_keys=True)}
    selection = None
    issue = None
    if (found and absent) or (len(distinct) > 1 and rule.kind != "text"):
        status, issue = "conflict", "incompatible_values"
    elif capped or undecidable or len(distinct) > 1:
        status, issue = "needs_review", "candidate_limit" if capped else (
            "ambiguous_value" if undecidable else "multiple_text_clauses"
        )
    elif found or absent:
        status = "found" if found else "not_applicable"
        selection = (found or absent)[0]
    else:
        status = "missing"
        issue = "incomplete_page_coverage" if incomplete else "no_supported_evidence"
    return {
        "key": rule.key, "status": status, "issue": issue,
        "selected_candidate_id": selection["candidate_id"] if selection else None,
        "normalized_value": selection["normalized_value"] if selection else None,
        "confidence_indicator": selection["confidence_indicator"] if selection else None,
        "candidates": candidates,
    }


def validate_dates(fields: list[dict]) -> None:
    by_key = {field["key"]: field for field in fields}
    chosen = {key: field["normalized_value"] for key, field in by_key.items()}
    for earlier, later in (
        ("publication_date", "pre_bid_meeting_date"), ("publication_date", "submission_deadline"),
        ("pre_bid_meeting_date", "submission_deadline"), ("submission_deadline", "bid_opening_date"),
    ):
        first, second = by_key[earlier], by_key[later]
        a, b = chosen[earlier], chosen[later]
        if not a or not b:
            continue
        reversed_order = a["date"] > b["date"] or (
            a["date"] == b["date"] and "time" in a and "time" in b and a["time"] > b["time"]
        )
        if reversed_order:
            for field in (first, second):
                field.update(status="needs_review", issue="date_sequence",
                             selected_candidate_id=None, normalized_value=None, confidence_indicator=None)
