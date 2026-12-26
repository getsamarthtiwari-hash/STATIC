import io

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from static_core.document_intake import (
    MAX_DOCUMENT_PAGES,
    MAX_DOCUMENT_TEXT_CHARS,
    DocumentIntakeError,
    extract_document,
)


def _pdf_with_text(text: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    font_reference = writer._add_object(font)
    resources = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {NameObject("/F1"): font_reference}
            )
        }
    )
    page[NameObject("/Resources")] = resources
    stream = DecodedStreamObject()
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream.set_data(f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def test_extract_utf8_text_and_sanitize_filename() -> None:
    result = extract_document(
        b"\xef\xbb\xbfHello\r\nlocal world",
        r"C:\\Users\\Example\\notes.txt",
    )

    assert result.filename == "notes.txt"
    assert result.format == "txt"
    assert result.text == "Hello\nlocal world"
    assert result.page_count is None
    assert result.character_count == len(result.text)


def test_extract_pdf_text_with_page_marker() -> None:
    result = extract_document(_pdf_with_text("Hello local PDF"), "sample.pdf")

    assert result.filename == "sample.pdf"
    assert result.format == "pdf"
    assert result.page_count == 1
    assert "Hello local PDF" in result.text
    assert "[Page 1]" in result.text


def test_reject_scanned_or_image_only_pdf_without_ocr() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    output = io.BytesIO()
    writer.write(output)

    with pytest.raises(DocumentIntakeError, match="not OCR-processed"):
        extract_document(output.getvalue(), "scan.pdf")


@pytest.mark.parametrize(
    ("data", "filename", "message"),
    [
        (b"", "notes.txt", "empty"),
        (b"not utf8: \xff", "notes.txt", "UTF-8"),
        (b"payload", "archive.docx", "Only PDF, TXT, and Markdown"),
        (b"not a pdf", "sample.pdf", "valid PDF header"),
    ],
)
def test_reject_invalid_or_unsupported_documents(data, filename, message) -> None:
    with pytest.raises(DocumentIntakeError, match=message):
        extract_document(data, filename)


def test_reject_text_over_character_limit() -> None:
    with pytest.raises(DocumentIntakeError, match="character limit"):
        extract_document(
            ("x" * (MAX_DOCUMENT_TEXT_CHARS + 1)).encode("utf-8"),
            "large.txt",
        )


def test_reject_pdf_with_too_many_pages() -> None:
    writer = PdfWriter()
    for _ in range(MAX_DOCUMENT_PAGES + 1):
        writer.add_blank_page(width=612, height=792)
    output = io.BytesIO()
    writer.write(output)

    with pytest.raises(DocumentIntakeError, match="limited to"):
        extract_document(output.getvalue(), "many-pages.pdf")
