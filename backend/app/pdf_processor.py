"""PDF text extraction using pypdf with page boundaries and layout preservation."""

from io import BytesIO
from typing import Tuple
from pypdf import PdfReader


def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> Tuple[str, int, bool]:
    """
    Extract text from all pages of an uploaded PDF, preserving page boundaries.
    Returns (extracted_text, num_pages, likely_scanned).
    """
    reader = PdfReader(BytesIO(pdf_bytes))
    num_pages = len(reader.pages)
    pages_text = []

    for idx, page in enumerate(reader.pages, start=1):
        text = ""
        try:
            text = page.extract_text(extraction_mode="layout") or ""
        except Exception:
            text = ""
        if not text.strip():
            text = page.extract_text() or ""

        cleaned_lines = [line.rstrip() for line in text.splitlines() if line.strip()]
        if cleaned_lines:
            pages_text.append(f"--- Page {idx} ---\n" + "\n".join(cleaned_lines))

    full_text = "\n\n".join(pages_text).strip()
    likely_scanned = num_pages > 0 and len(full_text) < 40
    return full_text, num_pages, likely_scanned
