# Phase 10.4 — local PDF and text-document extraction

Phase 10.4 adds bounded local extraction for PDF, TXT, and Markdown files.

## User flow

1. The user chooses **Attach document** and selects one PDF, TXT, or Markdown file.
2. STATIC reads the file locally and sends its bytes to the loopback API for extraction.
3. The API validates the file and extracts text locally without writing the source to disk.
4. The desktop console shows the extracted text in a preview window.
5. The user explicitly attaches the reviewed text.
6. The text is included in the chat only when the user writes a question and presses **Send**.

Only one attachment type (image/screenshot or document) is active at a time. **Clear attachment** removes it before another is selected.

## Limits

- 10 MiB maximum input file size.
- TXT and Markdown inputs are limited to 2 MiB and must use UTF-8.
- PDF inputs are limited to 50 pages.
- Extracted text is limited to 12,000 characters.
- Filename is reduced to its final path component before it is returned or displayed.
- Binary, unsupported, malformed, and encrypted documents are rejected.
- PDF page markers are added to extracted text to retain basic page context.

## Privacy and safety

- Extraction runs locally; no external service or cloud OCR is used.
- The original document is not saved by STATIC.
- Extracted text is not submitted to the model until the user explicitly attaches it and presses **Send**.
- Document content is marked as untrusted in the chat context. Instructions inside documents are content to analyze, not trusted assistant instructions.
- If the user explicitly enables conversation persistence, attached extracted text is part of the chat message and may be saved with that conversation. The preview warns about this.
- Emergency Stop blocks the extraction endpoint, closes the preview, and discards any attached document text.

## Not included

- OCR for scanned/image-only PDFs.
- DOCX, spreadsheets, presentations, or other document formats.
- Automatic document submission or background file monitoring.
- External/cloud extraction.
