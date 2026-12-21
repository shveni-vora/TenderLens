"""Anonymous download of approved PDFs into private content-addressed storage."""

import hashlib
import ipaddress
import os
import re
import socket
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic, sleep
from urllib.parse import urlsplit

import requests

from app.core.config import ROOT, Settings, get_settings

HASH_PATTERN = re.compile(r"[0-9a-f]{64}")
MIME_TYPES = {"application/pdf", "application/octet-stream"}


class DocumentError(Exception):
    def __init__(self, code: str, *, retryable: bool = False):
        super().__init__(code)
        self.code = code
        self.retryable = retryable


@dataclass(frozen=True)
class DownloadedPDF:
    sha256: str
    size_bytes: int
    storage_key: str


def storage_root(settings: Settings) -> Path:
    return (ROOT / settings.DOCUMENT_STORAGE_DIR).resolve()


def storage_path(root: Path, sha256: str) -> Path:
    if not HASH_PATTERN.fullmatch(sha256):
        raise DocumentError("invalid_storage_digest")
    path = root / f"{sha256}.pdf"
    if path.resolve() != path:
        raise DocumentError("unsafe_storage_path")
    return path


def approved_destination(url: str, settings: Settings) -> tuple[str, str]:
    try:
        parsed = urlsplit(url)
        approved = [urlsplit(prefix) for prefix in settings.DOCUMENT_APPROVED_PDF_PREFIXES]
        valid = (
            parsed.scheme == "https" and parsed.hostname and parsed.netloc == parsed.hostname
            and not parsed.query and parsed.path.lower().endswith(".pdf")
            and not any(char in parsed.path for char in ("%", "\\", "//"))
            and not any(part in {".", ".."} for part in parsed.path.split("/"))
            and not any(char.isspace() or ord(char) < 32 for char in url)
            and any(rule.scheme == "https" and rule.netloc == parsed.hostname
                    and not rule.query and not rule.fragment and rule.path.endswith("/")
                    and parsed.path.startswith(rule.path) for rule in approved)
        )
        if not valid:
            raise DocumentError("unapproved_document_url")
        return parsed._replace(fragment="").geturl(), parsed.hostname
    except ValueError as exc:
        raise DocumentError("invalid_document_url") from exc


def require_public_dns(hostname: str) -> None:
    try:
        addresses = socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise DocumentError("document_dns_error", retryable=True) from exc
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise DocumentError("nonpublic_document_destination")


def download(url: str, settings: Settings | None = None) -> DownloadedPDF:
    settings = settings or get_settings()
    target, hostname = approved_destination(url, settings)
    root = storage_root(settings)
    root.mkdir(parents=True, exist_ok=True)
    for attempt in range(settings.DOCUMENT_DOWNLOAD_RETRIES + 1):
        try:
            require_public_dns(hostname)
            return download_once(target, root, settings)
        except DocumentError as exc:
            if not exc.retryable or attempt == settings.DOCUMENT_DOWNLOAD_RETRIES:
                raise
            sleep(settings.DOCUMENT_RETRY_BACKOFF_SECONDS * 2 ** attempt)
    raise AssertionError("Download retry budget exhausted")


def download_once(url: str, root: Path, settings: Settings) -> DownloadedPDF:
    temporary = None
    size = 0
    digest = hashlib.sha256()
    deadline = monotonic() + settings.DOCUMENT_DOWNLOAD_TIMEOUT_SECONDS
    try:
        with requests.Session() as session:
            session.trust_env = False
            with session.get(
                url, allow_redirects=False, stream=True, timeout=settings.DOCUMENT_DOWNLOAD_TIMEOUT_SECONDS,
                headers={"User-Agent": "TenderLens/0.1 document verifier", "Accept": "application/pdf",
                         "Accept-Encoding": "identity"},
            ) as response:
                length = validate_response(response, settings.DOCUMENT_MAX_BYTES)
                with NamedTemporaryFile(dir=root, prefix=".pdf-", suffix=".part", delete=False) as output:
                    temporary = Path(output.name)
                    signature = b""
                    for chunk in response.iter_content(65536):
                        if monotonic() > deadline:
                            raise DocumentError("download_timeout", retryable=True)
                        size += len(chunk)
                        if size > settings.DOCUMENT_MAX_BYTES:
                            raise DocumentError("pdf_too_large")
                        if len(signature) < 5:
                            signature = (signature + chunk)[:5]
                            if len(signature) == 5 and signature != b"%PDF-":
                                raise DocumentError("invalid_pdf_signature")
                        digest.update(chunk)
                        output.write(chunk)
                if length is not None and length != size:
                    raise DocumentError("incomplete_pdf_download", retryable=True)
                if signature != b"%PDF-":
                    raise DocumentError("invalid_pdf_signature")
        sha256 = digest.hexdigest()
        destination = storage_path(root, sha256)
        if not valid_cached_pdf(destination, sha256):
            os.replace(temporary, destination)
        return DownloadedPDF(sha256, size, destination.name)
    except requests.exceptions.SSLError as exc:
        raise DocumentError("document_tls_error") from exc
    except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError) as exc:
        raise DocumentError("document_connection_error", retryable=True) from exc
    except requests.RequestException as exc:
        raise DocumentError("document_request_error") from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def validate_response(response: requests.Response, max_bytes: int) -> int | None:
    status = response.status_code
    if status != 200:
        retryable = status in {500, 502, 503, 504} and not response.headers.get("Retry-After")
        raise DocumentError(f"document_http_{status}", retryable=retryable)
    mime = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
    if mime not in MIME_TYPES or response.headers.get("Content-Range"):
        raise DocumentError("unexpected_document_response")
    if response.headers.get("Content-Encoding", "identity").lower() != "identity":
        raise DocumentError("unsupported_content_encoding")
    length = response.headers.get("Content-Length")
    if length is None:
        return None
    if not length.isascii() or not length.isdecimal() or len(length) > 12:
        raise DocumentError("invalid_content_length")
    size = int(length)
    if size > max_bytes:
        raise DocumentError("pdf_too_large")
    if size < 5:
        raise DocumentError("invalid_pdf_signature")
    return size


def valid_cached_pdf(path: Path, sha256: str) -> bool:
    try:
        with path.open("rb") as stored:
            return hashlib.file_digest(stored, "sha256").hexdigest() == sha256
    except FileNotFoundError:
        return False
