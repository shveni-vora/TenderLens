"""PDF downloader protections, extraction states, and administrative lifecycle tests."""

import hashlib
from datetime import datetime, timezone
from pathlib import Path

import pymupdf
import pytest
from bson import ObjectId

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.modules.documents import download as downloader
from app.modules.documents.download import DocumentError, DownloadedPDF
from app.modules.documents.extraction import extract_pdf
from app.modules.documents.service import discover, process

URL = "https://diprfile.rajasthan.gov.in/nitRelease/2753/2026/153-UT.pdf"


def make_pdf(path: Path) -> None:
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((70, 70), "Notice Inviting Tender")
        page.insert_text((70, 90), "Official notice verification and sample text.")
        for x in [60, 180, 300]:
            page.draw_line((x, 140), (x, 200))
        for y in [140, 160, 180, 200]:
            page.draw_line((60, y), (300, y))
        for row, words in enumerate([("Item", "Cost"), ("Pipe", "800"), ("Pump", "100")]):
            for col, word in enumerate(words):
                page.insert_text((70 + col * 120, 155 + row * 20), word)
        doc.save(path)


def test_page_text_tables_and_extraction_limits(tmp_path):
    path = tmp_path / "sample.pdf"
    make_pdf(path)
    result = extract_pdf(path, 10, 1000, 10, 20)
    page = result["pages"][0]
    assert result["status"] == "extracted"
    assert page["page_number"] == 1
    assert page["headings"] == [{"line_number": 1, "text": "Notice Inviting Tender"}]
    assert page["sections"][0]["start_line"] == 1
    assert page["sections"][0]["end_line"] == len(page["text"].splitlines())
    assert page["tables"][0]["rows"][1] == ["Pipe", "800"]
    assert extract_pdf(path, 10, 30, 0, 20)["issues"] == ["text_truncated"]


def test_empty_scanned_encrypted_and_corrupted_pdfs(tmp_path):
    source = tmp_path / "source.pdf"
    make_pdf(source)
    scan = tmp_path / "scan.pdf"
    with pymupdf.open(source) as digital, pymupdf.open() as scans:
        page = scans.new_page()
        page.insert_image(page.rect, pixmap=digital[0].get_pixmap())
        scans.new_page()
        scans.save(scan)
    result = extract_pdf(scan, 10, 1000, 0, 20)
    assert result["status"] == "requires_review"
    assert result["pages"][0]["issues"] == ["ocr_or_manual_review"]
    assert result["pages"][1]["issues"] == ["no_page_text"]
    assert all(not page["has_text"] for page in result["pages"])
    capped = extract_pdf(scan, 1, 1000, 0, 20)
    assert "page_limit" in capped["issues"] and len(capped["pages"]) == 1

    encrypted = tmp_path / "encrypted.pdf"
    with pymupdf.open(source) as digital:
        digital.save(encrypted, encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="reader")
    assert extract_pdf(encrypted, 10, 1000, 0, 20)["issues"] == ["encrypted_pdf"]
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"%PDF-1.7\nThis is corrupted")
    assert extract_pdf(broken, 10, 1000, 0, 20)["status"] == "failed"
    blank = tmp_path / "blank.pdf"
    with pymupdf.open() as doc:
        doc.new_page()
        doc.save(blank)
    assert "empty_pdf" in extract_pdf(blank, 10, 1000, 0, 20)["issues"]


class FakeResponse:
    def __init__(self, body, *, status=200, headers=None):
        self.body = body
        self.status_code = status
        self.headers = headers if headers is not None else {"Content-Type": "application/pdf"}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        pass

    def iter_content(self, _chunk_size):
        yield self.body[:3]
        yield self.body[3:]


@pytest.fixture
def fake_network(monkeypatch):
    replies = []
    seen = []

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def get(self, url, **kwargs):
            seen.append((url, kwargs, self.trust_env))
            return replies.pop(0)

    monkeypatch.setattr(downloader.requests, "Session", FakeSession)
    monkeypatch.setattr(downloader, "require_public_dns", lambda _: None)
    return replies, seen


def test_stream_hash_deduplication_and_bounded_retries(tmp_path, fake_network):
    replies, seen = fake_network
    original = tmp_path / "original.pdf"
    make_pdf(original)
    content = original.read_bytes()
    replies.extend([FakeResponse(b"", status=502), FakeResponse(content), FakeResponse(content)])
    settings = Settings(DOCUMENT_STORAGE_DIR=tmp_path / "store", DOCUMENT_RETRY_BACKOFF_SECONDS=0)
    first = downloader.download(URL, settings)
    second = downloader.download(URL, settings)
    assert first == second
    assert first.sha256 == hashlib.sha256(content).hexdigest()
    assert first.size_bytes == len(content)
    assert len(list(settings.DOCUMENT_STORAGE_DIR.iterdir())) == 1
    assert len(seen) == 3 and all(not kw["allow_redirects"] and not trusted for _, kw, trusted in seen)


@pytest.mark.parametrize(("status", "headers", "body", "code"), [
    (302, {}, b"", "document_http_302"),
    (403, {}, b"", "document_http_403"),
    (429, {}, b"", "document_http_429"),
    (206, {}, b"", "document_http_206"),
    (200, {"Content-Type": "text/html"}, b"<html>captcha</html>", "unexpected_document_response"),
    (200, {"Content-Type": "application/pdf"}, b"not a PDF", "invalid_pdf_signature"),
    (200, {"Content-Type": "application/pdf", "Content-Length": "999"}, b"", "pdf_too_large"),
    (200, {"Content-Type": "application/pdf", "Content-Length": "40"}, b"%PDF- short", "incomplete_pdf_download"),
    (200, {"Content-Type": "application/pdf"}, b"%PDF-" + b"a" * 150, "pdf_too_large"),
])
def test_bad_downloads_leave_no_artifacts(tmp_path, fake_network, status, headers, body, code):
    fake_network[0].append(FakeResponse(body, status=status, headers=headers))
    settings = Settings(DOCUMENT_STORAGE_DIR=tmp_path, DOCUMENT_MAX_BYTES=100, DOCUMENT_DOWNLOAD_RETRIES=0)
    with pytest.raises(DocumentError, match=code):
        downloader.download(URL, settings)
    assert not list(tmp_path.iterdir())


def test_unapproved_paths_hosts_and_private_addresses(monkeypatch):
    settings = Settings()
    for url in (URL + "?token=example", URL.replace("https", "http"),
                URL.replace("/2753/", "/../"), URL.replace("diprfile.", "private.")):
        with pytest.raises(DocumentError, match="unapproved_document_url"):
            downloader.approved_destination(url, settings)
    assert downloader.approved_destination(URL + "#page=2", settings)[0] == URL
    monkeypatch.setattr(downloader.socket, "getaddrinfo", lambda *args, **kwargs: [
        (2, 1, 6, "", ("127.0.0.1", 443)),
    ])
    with pytest.raises(DocumentError, match="nonpublic_document_destination"):
        downloader.require_public_dns("diprfile.rajasthan.gov.in")


def test_admin_retry_and_page_evidence(client, mock_db, monkeypatch, tmp_path):
    settings = get_settings()
    monkeypatch.setattr(settings, "DOCUMENT_STORAGE_DIR", tmp_path)
    path = tmp_path / "sample.pdf"
    make_pdf(path)
    data = path.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    (tmp_path / f"{sha256}.pdf").write_bytes(data)
    attempts = []

    def fetch(url, config):
        attempts.append(url)
        if len(attempts) == 1:
            raise DocumentError("document_connection_error", retryable=True)
        return DownloadedPDF(sha256, len(data), f"{sha256}.pdf")

    monkeypatch.setattr("app.modules.documents.service.download", fetch)
    pdf_urls = [URL, URL.replace("153-UT.pdf", "other.pdf")]
    tender = {"is_demo": False, "document_urls": pdf_urls}
    mock_db.tenders.insert_one(tender)
    prefix = "/api/v1/admin"
    assert client.get(f"{prefix}/document-jobs").status_code == 401
    password = "DocumentPassword123!"
    mock_db.users.insert_one({
        "full_name": "Document Admin", "email": "doc-admin@example.com",
        "password_hash": hash_password(password), "role": "admin", "is_active": True,
        "created_at": datetime.now(timezone.utc),
    })
    signed_in = client.post("/api/v1/auth/login", json={"email": "doc-admin@example.com", "password": password})
    headers = {"Authorization": f"Bearer {signed_in.json()['access_token']}"}
    endpoint = f"{prefix}/tenders/{tender['_id']}/documents/discover"
    jobs = client.post(endpoint, headers=headers).json()
    assert len(jobs) == 2 and {job["status"] for job in jobs} == {"discovered"}
    assert client.post(endpoint, headers=headers).json() == jobs

    first = f"{prefix}/document-jobs/{jobs[0]['id']}"
    failed = client.post(f"{first}/process", headers=headers).json()
    assert failed["status"] == "failed" and failed["error_code"] == "document_connection_error"
    finished = client.post(f"{first}/retry", headers=headers).json()
    assert finished["status"] == "extracted" and finished["attempts"] == 2
    second = f"{prefix}/document-jobs/{jobs[1]['id']}"
    duplicate = client.post(f"{second}/process", headers=headers).json()
    assert duplicate["document_id"] == finished["document_id"]
    assert mock_db.document_pages.count_documents({}) == 1
    assert mock_db.tender_documents.count_documents({}) == 1
    assert client.get(first, headers=headers).json()["document"]["sha256"] == sha256
    assert len(client.get(f"{first}/pages", headers=headers).json()) == 1
    page = client.get(f"{second}/pages/1", headers=headers).json()
    assert page["evidence"]["source_url"] == jobs[1]["source_url"]
    assert page["evidence"]["page_number"] == 1
    assert "Notice Inviting Tender" in page["text"]
    assert client.post(f"{first}/retry", headers=headers).status_code == 409
    assert {log["event"] for log in client.get(f"{first}/logs", headers=headers).json()} >= {
        "download_pending", "downloaded", "processing", "failed", "extracted",
    }


def test_demo_job_never_downloads(mock_db):
    tender = {"is_demo": True, "document_urls": [URL]}
    mock_db.tenders.insert_one(tender)
    job, = discover(mock_db, tender)
    result = process(mock_db, job["_id"])
    assert result["status"] == "failed" and result["error_code"] == "demo_download_disabled"


def test_unchanged_link_is_rediscovered_for_a_new_tender_version(mock_db):
    tender = {"is_demo": False, "document_urls": [URL], "current_version_id": ObjectId()}
    mock_db.tenders.insert_one(tender)
    first, = discover(mock_db, tender)
    assert discover(mock_db, tender)[0]["_id"] == first["_id"]
    tender["current_version_id"] = ObjectId()
    second, = discover(mock_db, tender)
    assert second["_id"] != first["_id"]
    assert second["tender_version_id"] == tender["current_version_id"]
