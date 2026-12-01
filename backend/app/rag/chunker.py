"""Deterministic, boundary-aware text chunking."""

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TextChunk:
    """Text content and optional source page for one indexed passage."""

    text: str
    page_number: int | None = None


def chunk_text(
    text: str,
    chunk_size: int = 800,
    overlap: int = 120,
    page_number: int | None = None,
) -> list[TextChunk]:
    """Split text into bounded overlapping chunks, preferring nearby boundaries."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []

    chunks: list[TextChunk] = []
    start = 0
    text_length = len(normalized)
    while start < text_length:
        end = min(start + chunk_size, text_length)
        if end < text_length:
            boundary = max(
                normalized.rfind(". ", start + chunk_size // 2, end),
                normalized.rfind(" ", start + chunk_size // 2, end),
            )
            if boundary > start:
                end = boundary + (1 if normalized[boundary] == "." else 0)
        content = normalized[start:end].strip()
        if content:
            chunks.append(TextChunk(text=content, page_number=page_number))
        if end >= text_length:
            break
        start = max(start + 1, end - overlap)
    return chunks
