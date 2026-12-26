"""Bounded local extraction for plain-text and PDF documents."""

import io
from dataclasses import dataclass
from pathlib import PureWindowsPath

from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
MAX_TEXT_DOCUMENT_BYTES = 2 * 1024 * 1024
MAX_DOCUMENT_PAGES = 50
MAX_DOCUMENT_TEXT_CHARS = 12_000
SUPPORTED_DOCUMENT_SUFFIXES = {".pdf", ".txt", ".md"}


class DocumentIntakeError(ValueError):
    """A document is invalid, unsupported, or exceeds a safe limit."""


@dataclass(frozen=True)
class ExtractedDocument:
    """Extracted text and safe, non-sensitive document metadata."""

    filename: str
    format: str
    text: str
    page_count: int | None
    character_count: int


def _safe_filename(filename: str) -> str:
    safe = PureWindowsPath(filename.replace("/", "\\")).name
    if not safe or safe in {".", ".."}:
        raise DocumentIntakeError("A valid document filename is required.")
    if len(safe) > 255:
        raise DocumentIntakeError("The document filename is too long.")
    return safe


def _normalize_text(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = [
        character
        for character in normalized
        if character in "\\n\\t" or ord(character) >= 32
    ]
    normalized = "".join(cleaned).strip()
    if not normalized:
        raise DocumentIntakeError(
            "No extractable text was found. Scanned PDFs and image-only documents "
            "are not OCR-processed."
        )
    if len(normalized) > MAX_DOCUMENT_TEXT_CHARS:
        raise DocumentIntakeError(
            f"Extracted text exceeds the {MAX_DOCUMENT_TEXT_CHARS:,}-character limit."
        )
    return normalized


def extract_document(data: bytes, filename: str) -> ExtractedDocument:
    """Extract bounded text without writing files or using external services."""
    if not data:
        raise DocumentIntakeError("The document is empty.")
    if len(data) > MAX_DOCUMENT_BYTES:
        raise DocumentIntakeError("The document exceeds the 10 MiB input limit.")

    safe_name = _safe_filename(filename)
    suffix = PureWindowsPath(safe_name).suffix.casefold()
    if suffix not in SUPPORTED_DOCUMENT_SUFFIXES:
        raise DocumentIntakeError("Only PDF, TXT, and Markdown documents are supported.")

    if suffix in {".txt", ".md"}:
        if len(data) > MAX_TEXT_DOCUMENT_BYTES:
            raise DocumentIntakeError("Text documents must not exceed 2 MiB.")
        try:
            text = data.decode("utf-8-sig", errors="strict")
        except UnicodeDecodeError as exc:
            raise DocumentIntakeError("Text documents must use UTF-8 encoding.") from exc
        extracted = _normalize_text(text)
        return ExtractedDocument(
            filename=safe_name,
            format=suffix[1:],
            text=extracted,
            page_count=None,
            character_count=len(extracted),
        )

    if b"%PDF-" not in data[:1024]:
        raise DocumentIntakeError("The selected file does not contain a valid PDF header.")
    try:
        reader = PdfReader(io.BytesIO(data), strict=True)
        if reader.is_encrypted:
            raise DocumentIntakeError("Encrypted PDFs are not supported.")
        page_count = len(reader.pages)
        if page_count < 1:
            raise DocumentIntakeError("The PDF does not contain any pages.")
        if page_count > MAX_DOCUMENT_PAGES:
            raise DocumentIntakeError(
                f"PDFs are limited to {MAX_DOCUMENT_PAGES} pages."
            )
        page_text: list[str] = []
        character_count = 0
        for page_number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            character_count += len(text)
            if character_count > MAX_DOCUMENT_TEXT_CHARS:
                raise DocumentIntakeError(
                    f"Extracted text exceeds the {MAX_DOCUMENT_TEXT_CHARS:,}-character limit."
                )
            if text.strip():
                page_text.append(f"[Page {page_number}]\n{text.strip()}")
    except DocumentIntakeError:
        raise
    except (PdfReadError, OSError, ValueError, TypeError) as exc:
        raise DocumentIntakeError("The PDF could not be read safely.") from exc

    extracted = _normalize_text("\n\n".join(page_text))
    return ExtractedDocument(
        filename=safe_name,
        format="pdf",
        text=extracted,
        page_count=page_count,
        character_count=len(extracted),
    )
