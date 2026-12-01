"""Text and PDF document extraction."""

from pathlib import Path

# Why pypdf? It extracts page-aware text from PDFs locally, keeping document
# contents on the user's own deployment rather than sending them to a parser API.
from pypdf import PdfReader

from app.exceptions import UnsupportedDocumentError

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}


def load_document(path: Path) -> list[tuple[int | None, str]]:
    """Extract text as ordered (page number, content) pairs."""
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise UnsupportedDocumentError(f"Unsupported file type: {suffix or 'unknown'}")
    if suffix == ".pdf":
        reader = PdfReader(str(path))
        return [
            (page_number, page.extract_text() or "")
            for page_number, page in enumerate(reader.pages, start=1)
        ]
    return [(None, path.read_text(encoding="utf-8"))]
