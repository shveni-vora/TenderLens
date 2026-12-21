"""Score selected field labels on exact, checksum-pinned official PDF pages."""

import argparse
import hashlib
import json
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
import sys

import pymupdf

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))

from app.modules.documents.extraction import headings, normalize_text, read_tables
from app.modules.intelligence.engine import EvidencePage, extract


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample_directory", type=Path)
    args = parser.parse_args()
    labels = json.loads((root / "docs/verification/extraction_labels.json").read_text(encoding="utf-8"))
    totals = Counter()
    by_field = {}
    errors = []
    for item in labels:
        path = args.sample_directory / item["file"]
        with path.open("rb") as pdf:
            if hashlib.file_digest(pdf, "sha256").hexdigest() != item["sha256"]:
                raise SystemExit(f"Checksum differs for {path.name}")
        page_number = item["page"]
        with pymupdf.open(path) as document:
            page = document[page_number - 1]
            text = normalize_text(page.get_text("text", sort=True))
            with redirect_stdout(sys.stderr):
                tables, _ = read_tables(page, 3)
        evidence = EvidencePage(item["sha256"], item["source_url"], page_number, text,
                                tuple(tables), tuple(headings(text)))
        predicted = {result["key"]: result for result in extract([evidence])}
        for key, expected in item["labels"].items():
            result = predicted[key]
            selection = next((candidate for candidate in result["candidates"]
                              if candidate["candidate_id"] == result["selected_candidate_id"]), None)
            valid_evidence = bool(selection and any(
                ref["source_url"] == item["source_url"] and ref["page_number"] == page_number and ref["excerpt"]
                for ref in selection["evidence"]
            ))
            actual = {"status": result["status"], "value": result["normalized_value"]}
            exact = actual == expected and (expected["status"] != "found" or valid_evidence)
            positive = expected["status"] == "found"
            emitted = actual["status"] == "found"
            counts = {
                "checks": 1, "exact": int(exact), "labelled_values": int(positive),
                "emitted_values": int(emitted), "correct_values": int(positive and exact),
            }
            totals.update(counts)
            by_field.setdefault(key, Counter()).update(counts)
            if not exact:
                errors.append({"file": item["file"], "page": page_number, "field": key,
                               "expected": expected, "actual": actual, "issue": result["issue"]})
    print(json.dumps({"counts": totals, "by_field": by_field, "errors": errors}, indent=2))


if __name__ == "__main__":
    main()
