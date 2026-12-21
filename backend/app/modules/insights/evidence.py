"""Source fragments for classification and extractive summaries."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Fragment:
    text: str
    source_url: str
    role: str
    document_id: object = None
    page_number: int | None = None
    section: str | None = None

    def citation(self) -> dict:
        return {"source_url": self.source_url, "document_ref": self.document_id,
                "page_number": self.page_number, "excerpt": self.text,
                "origin": "document" if self.document_id is not None else "tender_metadata"}


LABELS = {
    "bid title": "title", "tender title": "title", "name of work": "scope",
    "name of the work": "scope", "scope of work": "scope", "scope of supply": "scope",
    "department name": "department", "government department": "department",
    "work location": "location", "site location": "location", "place of delivery": "location",
    "bid type": "procurement_type", "type of procurement": "procurement_type",
    "nature of procurement": "procurement_type", "procurement type": "procurement_type",
    "bid sub type": "category", "bid subtype": "category",
    "technical specifications": "technical",
}
SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")
DEPENDENT = re.compile(r"^(?:however|unless|therefore|except|subject to|if|these|this|it|they)\b", re.I)


def normalized(text: str) -> str:
    return " ".join(text.split())


def fragments(snapshot: dict, pages: list) -> list[Fragment]:
    items = []
    url = snapshot.get("source_url")
    if isinstance(url, str) and url.startswith(("https://", "http://")):
        for key, role in (
            ("title", "title"), ("government_department", "department"), ("location", "location"),
            ("category", "category"), ("procurement_type", "procurement_type"),
        ):
            value = snapshot.get(key)
            if isinstance(value, str) and value.strip():
                items.append(Fragment(normalized(value), url, role))
    for page in pages:
        for table in page.tables:
            for row in table.get("rows", []):
                cells = [normalized(cell) for cell in row if isinstance(cell, str) and cell.strip()]
                if len(cells) == 3 and cells[0].rstrip(".").isdigit():
                    cells.pop(0)
                role = LABELS.get(cells[0].casefold().rstrip(":")) if len(cells) == 2 else None
                if role and 2 <= len(cells[1]) <= 320:
                    items.append(Fragment(cells[1], page.source_url, role, page.document_id, page.page_number,
                                          cells[0]))
        section = None
        lines = page.text.splitlines()
        headings = {item["line_number"]: item["text"] for item in page.headings}
        pending = []
        for number, line in enumerate(lines + [""], 1):
            text = normalized(line)
            if not text or number in headings:
                items.extend(paragraph_fragments(pending, section, page))
                pending = []
                if number in headings:
                    section = headings[number]
                continue
            # Only explicitly delimited inline labels. Avoid treating an address as the delivery location.
            match = re.fullmatch(r"([^:]{3,55}):\s*(.{2,320})", text)
            label = match[1].casefold() if match else None
            if label in LABELS:
                items.extend(paragraph_fragments(pending, section, page))
                pending = []
                items.append(Fragment(match[2], page.source_url, LABELS[label], page.document_id,
                                      page.page_number, match[1]))
            else:
                pending.append(text)
    return items


def paragraph_fragments(lines: list[str], section: str | None, page) -> list[Fragment]:
    if not lines:
        return []
    # Quote short passages intact so nearby qualifications survive extraction.
    paragraph = " ".join(lines)
    if len(paragraph) < 24 or not re.search(r"[.!?][\"”)]?$", paragraph):
        return []
    role = "scope" if section and re.match(r"^scope of (?:work|services|supply)", section, re.I) else "prose"
    if len(paragraph) <= 320:
        return [Fragment(paragraph, page.source_url, role, page.document_id, page.page_number, section)]
    # Rank isolated long-paragraph sentences for overview only. Skip sentences with adjacent qualifications.
    pieces = SENTENCE_BOUNDARY.split(paragraph)
    return [
        Fragment(sentence, page.source_url, "sentence", page.document_id, page.page_number, section)
        for index, sentence in enumerate(pieces)
        if 50 <= len(sentence) <= 260 and not DEPENDENT.match(sentence)
        and not (index + 1 < len(pieces) and DEPENDENT.match(pieces[index + 1]))
    ]
