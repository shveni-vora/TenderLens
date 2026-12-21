"""Run matching on three official tender samples and three realistic fictional profiles."""

import argparse
from contextlib import redirect_stdout
from hashlib import file_digest
import json
from pathlib import Path
import sys

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import Settings
from app.modules.documents.extraction import headings, normalize_text, read_tables
from app.modules.insights.classification import classify
from app.modules.insights.evidence import fragments
from app.modules.intelligence.engine import EvidencePage, extract
from app.modules.matching.eligibility import NOTICE_CLAUSE, evaluate_eligibility
from app.modules.matching.relevance import calculate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf_directory", type=Path)
    args = parser.parse_args()
    directory = ROOT / "docs" / "verification"
    sample = json.loads((directory / "matching_sample.json").read_text(encoding="utf-8"))
    records = {entry["file"]: entry for entry in json.loads(
        (directory / "extraction_labels.json").read_text(encoding="utf-8")
    )}
    evidence = {}
    for tender in sample["tenders"]:
        record = records[tender["extraction_sample"]]
        path = args.pdf_directory / tender["file"]
        with path.open("rb") as pdf:
            if file_digest(pdf, "sha256").hexdigest() != record["sha256"]:
                raise SystemExit(f"Unexpected PDF bytes for {path.name}")
        pages = []
        with pymupdf.open(path) as document:
            for number in tender["pages"]:
                page = document[number - 1]
                text = normalize_text(page.get_text("text", sort=True))
                with redirect_stdout(sys.stderr):
                    tables, _ = read_tables(page, 3)
                pages.append(EvidencePage(record["sha256"], record["source_url"], number,
                                          text, tuple(tables), tuple(headings(text))))
        snapshot = {**tender["snapshot"], "source_url": record["source_url"]}
        fields = {field["key"]: field for field in extract(pages, incomplete_evidence=True)}
        notices = [{"document_ref": page.document_id, "page_number": page.page_number, "source_url": page.source_url,
                    "excerpt": match[0]} for page in pages
                   for match in NOTICE_CLAUSE.finditer(" ".join(page.text[:5000].split()))][:5]
        evidence[tender["external_id"]] = (snapshot, fields, classify(fragments(snapshot, pages)), notices)
    weights = Settings().MATCH_WEIGHTS
    outputs = []
    for profile in sample["profiles"]:
        cases = []
        for external_id, (snapshot, fields, classification, notices) in evidence.items():
            relevance = calculate(profile, snapshot, fields, classification, weights)
            eligibility = evaluate_eligibility(fields, profile, True, notices)
            cases.append({"tender": external_id, "score": relevance["score"], "eligibility": eligibility["status"],
                          "points": {item["key"]: item["points"] for item in relevance["breakdown"]},
                          "tender_obligation_pages": [ref["page_number"] for ref in notices]})
        cases.sort(key=lambda case: -case["score"])
        outputs.append({"profile": profile["id"], "expected_first": profile["expected_first"],
                        "matched_expected": cases[0]["tender"] == profile["expected_first"], "results": cases})
    print(json.dumps(outputs, indent=2))


if __name__ == "__main__":
    main()
