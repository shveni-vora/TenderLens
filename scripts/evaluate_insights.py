"""Evaluate dimensions, labelled summary facts, and citations on official PDF pages."""

import argparse
from collections import Counter
from contextlib import redirect_stdout
import hashlib
import json
from pathlib import Path
import sys

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.modules.documents.extraction import headings, normalize_text, read_tables
from app.modules.intelligence.engine import EvidencePage, extract
from app.modules.insights.classification import classify
from app.modules.insights.evidence import fragments, normalized
from app.modules.insights.summarization import GROUPS, summarize


def ratio(numerator, denominator):
    return round(100 * numerator / denominator, 1) if denominator else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample_directory", type=Path)
    args = parser.parse_args()
    verification = ROOT / "docs" / "verification"
    cases = json.loads((verification / "insights_labels.json").read_text(encoding="utf-8"))
    labels = {entry["file"]: entry for entry in json.loads(
        (verification / "extraction_labels.json").read_text(encoding="utf-8")
    )}
    counts = Counter()
    results = []
    for case in cases:
        sample = labels[case["extraction_sample"]]
        with (args.sample_directory / case["file"]).open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() != sample["sha256"]:
                raise SystemExit(f"Checksum differs for {case['file']}")
        with pymupdf.open(args.sample_directory / case["file"]) as document:
            page = document[sample["page"] - 1]
            text = normalize_text(page.get_text("text", sort=True))
            with redirect_stdout(sys.stderr):
                tables, _ = read_tables(page, 3)
        page_ref = EvidencePage(sample["sha256"], sample["source_url"], sample["page"],
                                text, tuple(tables), tuple(headings(text)))
        metadata = {**case["metadata"], "source_url": f"{sample['source_url']}#page={sample['page']}"}
        items = fragments(metadata, [page_ref])
        categories = classify(items)
        labels_found = {key: [item["label"] for item in values] for key, values in categories.items()}
        mismatches = {}
        for key, expected in case["expected"].items():
            actual = set(labels_found[key])
            reference = set(expected)
            counts["dimension_checks"] += 1
            counts["exact_dimensions"] += actual == reference
            counts["labelled_assignments"] += len(reference - {"Unclassified"})
            counts["emitted_assignments"] += len(actual - {"Unclassified"})
            counts["correct_assignments"] += len((actual & reference) - {"Unclassified"})
            if actual != reference:
                mismatches[key] = {"expected": expected, "actual": sorted(actual)}

        summary = summarize(items, extract([page_ref], incomplete_evidence=True), incomplete=True)
        sections = ("short_tender_card", "detailed_overview", *GROUPS, "key_conditions_and_risks")
        all_claims = {claim["text"]: claim for section in sections for claim in summary[section]}
        keyed = {claim["field"]: claim for claim in all_claims.values() if "field" in claim}
        for key, expected in sample["labels"].items():
            claim = keyed.get(key)
            counts["summary_field_checks"] += 1
            positive = expected["status"] == "found"
            exact = (claim is not None and claim["normalized_value"] == expected["value"]) if positive else claim is None
            counts["summary_exact"] += exact
            counts["summary_expected_values"] += positive
            counts["summary_correct_values"] += exact and positive

        text_pool = [normalized(text)]
        text_pool.extend(" | ".join(normalized(cell) for cell in row if cell)
                         for table in tables for row in table.get("rows", []))
        missing_citations = []
        for claim in all_claims.values():
            counts["unique_claims"] += 1
            supports = []
            for ref in claim["evidence"]:
                snippet = normalized(ref["excerpt"])
                if ref["page_number"] == sample["page"] and ref["document_ref"] == sample["sha256"] and ref["source_url"] == sample["source_url"]:
                    supports.append(any(snippet in source for source in text_pool))
                elif ref["page_number"] is None and ref["source_url"] == metadata["source_url"]:
                    supports.append(snippet in tuple(metadata.values()))
            if supports and all(supports):
                counts["claims_with_matching_source"] += 1
            else:
                missing_citations.append(claim["text"])
        results.append({"file": case["file"], "classified": labels_found, "classification_mismatches": mismatches,
                        "summary_sections": {section: [claim["text"] for claim in summary[section]] for section in sections},
                        "citation_mismatches": missing_citations})
    rates = {
        "classification_exact_dimensions_percent": ratio(counts["exact_dimensions"], counts["dimension_checks"]),
        "classification_precision_percent": ratio(counts["correct_assignments"], counts["emitted_assignments"]),
        "classification_recall_percent": ratio(counts["correct_assignments"], counts["labelled_assignments"]),
        "summary_exact_fields_percent": ratio(counts["summary_exact"], counts["summary_field_checks"]),
        "summary_value_recall_percent": ratio(counts["summary_correct_values"], counts["summary_expected_values"]),
        "summary_matching_citations_percent": ratio(counts["claims_with_matching_source"], counts["unique_claims"]),
    }
    print(json.dumps({"counts": counts, "rates": rates, "samples": results}, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
