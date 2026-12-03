"""Safe PDF validation and page-aware text extraction using PyPDF."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List

from pypdf import PdfReader
from pypdf.errors import PdfReadError

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")


class PDFProcessingError(RuntimeError):
    """Raised when an uploaded or local PDF cannot be safely parsed."""


@dataclass
class PageText:
    """Extracted text for a single PDF page with 1-based page number."""

    page_number: int
    text: str


@dataclass
class ExtractedPDF:
    """Result of validating and extracting text from a PDF document."""

    filename: str
    page_count: int
    file_hash: str
    file_size_bytes: int
    pages: List[PageText]


def sanitize_untrusted_text(text: str) -> str:
    """Strip control characters and normalize whitespace from untrusted PDF content."""
    cleaned = _CONTROL_CHARS_RE.sub("", text or "")
    lines = [_MULTI_SPACE_RE.sub(" ", line).rstrip() for line in cleaned.splitlines()]
    return "\n".join(lines).strip()


def validate_pdf_bytes(data: bytes, filename: str, max_mb: int = 25) -> None:
    """Validate file extension, size, and PDF magic header before parsing."""
    if not filename.lower().endswith(".pdf"):
        raise PDFProcessingError("Only .pdf files are supported.")
    if not data:
        raise PDFProcessingError("Uploaded PDF file is empty.")
    max_bytes = max_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise PDFProcessingError(
            f"File exceeds maximum allowed size of {max_mb} MB."
        )
    if not data[:1024].lstrip().startswith(b"%PDF-"):
        raise PDFProcessingError("Invalid PDF signature. File does not appear to be a valid PDF.")


def extract_pdf(file_path: Path, max_mb: int = 25) -> ExtractedPDF:
    """Read and extract page-by-page text from a PDF file safely."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise PDFProcessingError(f"PDF file not found: {path.name}")

    raw_bytes = path.read_bytes()
    validate_pdf_bytes(raw_bytes, path.name, max_mb=max_mb)
    file_hash = hashlib.sha256(raw_bytes).hexdigest()[:16]

    try:
        reader = PdfReader(str(path), strict=False)
    except PdfReadError as exc:
        raise PDFProcessingError(f"Malformed PDF '{path.name}': {exc}") from exc
    except Exception as exc:
        raise PDFProcessingError(f"Unable to open PDF '{path.name}': {exc}") from exc

    if reader.is_encrypted:
        try:
            decrypt_status = reader.decrypt("")
            if decrypt_status == 0:
                raise PDFProcessingError(
                    f"PDF '{path.name}' is password-protected/encrypted. Please upload an unencrypted PDF."
                )
        except PDFProcessingError:
            raise
        except Exception as exc:
            raise PDFProcessingError(
                f"PDF '{path.name}' is encrypted and cannot be read: {exc}"
            ) from exc

    total_pages = len(reader.pages)
    if total_pages == 0:
        raise PDFProcessingError(f"PDF '{path.name}' has 0 pages.")

    extracted_pages: List[PageText] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            raw_text = page.extract_text() or ""
        except Exception:
            raw_text = ""
        cleaned = sanitize_untrusted_text(raw_text)
        if cleaned:
            extracted_pages.append(PageText(page_number=idx, text=cleaned))

    if not extracted_pages:
        raise PDFProcessingError(
            f"No selectable text could be extracted from '{path.name}'. "
            "Scanned image-only PDFs require OCR before ingestion."
        )

    return ExtractedPDF(
        filename=path.name,
        page_count=total_pages,
        file_hash=file_hash,
        file_size_bytes=len(raw_bytes),
        pages=extracted_pages,
    )
