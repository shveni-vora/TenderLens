"""Bounded PyMuPDF extraction entry point. Run in a separate process for untrusted PDFs."""

import argparse
import json
import re
import unicodedata
from pathlib import Path

import pymupdf

SECTION = re.compile(
    r"^(?:\d+(?:\.\d+)*[.)]?\s+)?(?:notice inviting (?:tender|bid)s?|eligibility(?: criteria)?|"
    r"scope of (?:work|supply)|submission(?: of bids)?|bid security|earnest money(?: deposit)?|"
    r"technical specifications?|terms and conditions|critical dates|bid details|department details|"
    r"schedule of (?:work|requirements)|document requirements)\s*[:.\-]?$",
    re.IGNORECASE,
)
HORIZONTAL_SPACE = re.compile(r"[^\S\n]+")


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n"))
    value = "".join(char if char == "\n" or char == "\t" or ord(char) >= 32 else " " for char in value)
    lines = [HORIZONTAL_SPACE.sub(" ", line).strip() for line in value.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def headings(text: str) -> list[dict]:
    return [
        {"line_number": number, "text": line}
        for number, line in enumerate(text.splitlines(), 1) if len(line) <= 120 and SECTION.fullmatch(line)
    ][:50]


def sections(text: str, markers: list[dict]) -> list[dict]:
    stops = [marker["line_number"] - 1 for marker in markers[1:]] + [len(text.splitlines())]
    return [{"heading": marker["text"], "start_line": marker["line_number"], "end_line": stop}
            for marker, stop in zip(markers, stops)]


def read_tables(page, maximum: int) -> tuple[list[dict], list[str]]:
    if not maximum:
        return [], []
    try:
        detected = page.find_tables().tables
        tables = []
        for table in detected[:maximum]:
            cells = table.extract()[:50]
            rows = [[normalize_text(cell or "")[:200] for cell in row[:20]] for row in cells]
            tables.append({
                "bbox": [round(value, 2) for value in table.bbox],
                "rows": rows,
                "truncated": table.row_count > 50 or table.col_count > 20 or any(
                    len(cell or "") > 200 for row in cells for cell in row[:20]
                ),
            })
        return tables, ["table_limit"] if len(detected) > maximum or any(item["truncated"] for item in tables) else []
    except Exception:
        return [], ["table_extraction_failed"]


def extract_pdf(path: Path, max_pages: int, max_chars: int, table_pages: int, scan_threshold: int) -> dict:
    try:
        document = pymupdf.open(path, filetype="pdf")
    except (pymupdf.FileDataError, pymupdf.EmptyFileError):
        return {"status": "failed", "page_count": 0, "pages": [], "issues": ["corrupted_pdf"]}
    with document:
        if document.needs_pass or document.is_encrypted or (document.metadata or {}).get("encryption"):
            return {"status": "requires_review", "page_count": None, "pages": [], "issues": ["encrypted_pdf"]}
        page_count = document.page_count
        if not page_count:
            return {"status": "requires_review", "page_count": 0, "pages": [], "issues": ["empty_pdf"]}
        issues = set()
        if document.is_repaired:
            issues.add("repaired_pdf")
        if page_count > max_pages:
            issues.add("page_limit")
        pages = []
        for index in range(min(page_count, max_pages)):
            page_issues = []
            tables = []
            raw_text = ""
            try:
                page = document.load_page(index)
                raw_text = normalize_text(page.get_text("text", sort=True))
                if sum(character.isalnum() for character in raw_text) < scan_threshold and looks_scanned(page):
                    page_issues.append("ocr_or_manual_review")
                elif not any(character.isalnum() for character in raw_text):
                    page_issues.append("no_page_text")
                elif index < table_pages:
                    tables, table_issues = read_tables(page, 3)
                    page_issues.extend(table_issues)
            except Exception:
                page_issues.append("page_extraction_failed")
            if len(raw_text) > max_chars:
                page_issues.append("text_truncated")
            text = raw_text[:max_chars]
            markers = headings(text)
            readable = (
                any(character.isalnum() for character in text)
                and "ocr_or_manual_review" not in page_issues
                and "page_extraction_failed" not in page_issues
            )
            pages.append({
                "page_number": index + 1, "text": text, "headings": markers, "sections": sections(text, markers),
                "tables": tables,
                "has_text": readable, "issues": sorted(set(page_issues)),
            })
            issues.update(page_issues)

    if all("page_extraction_failed" in entry["issues"] for entry in pages):
        status = "failed"
    elif not any(entry["has_text"] for entry in pages) and issues == {"no_page_text"}:
        issues.add("empty_pdf")
        status = "requires_review"
    else:
        status = "requires_review" if issues else "extracted"
    return {"status": status, "page_count": page_count, "pages": pages, "issues": sorted(issues)}


def looks_scanned(page) -> bool:
    area = max(1, page.rect.width * page.rect.height)
    for item in page.get_image_info():
        left, top, right, bottom = item["bbox"]
        if (right - left) * (bottom - top) / area >= 0.25:
            return True
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("max_pages", type=int)
    parser.add_argument("max_chars", type=int)
    parser.add_argument("table_pages", type=int)
    parser.add_argument("scan_threshold", type=int)
    args = parser.parse_args()
    result = extract_pdf(args.input, args.max_pages, args.max_chars, args.table_pages, args.scan_threshold)
    args.output.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
