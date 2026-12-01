"""Boundary and overlap behavior for chunking."""

import pytest

from app.rag.chunker import chunk_text


def test_chunker_keeps_content_and_applies_overlap() -> None:
    """Long input should produce bounded chunks with shared overlap."""
    text = "First sentence. " + "middle " * 20 + "Final sentence."
    chunks = chunk_text(text, chunk_size=40, overlap=8)

    assert len(chunks) > 1
    assert all(len(chunk.text) <= 40 for chunk in chunks)
    assert chunks[0].text.startswith("First sentence.")
    assert chunks[-1].text.endswith("Final sentence.")
    assert chunks[0].text[-8:] in chunks[1].text


def test_chunker_handles_blank_input_and_page_metadata() -> None:
    """Blank text is ignored and page metadata is propagated."""
    assert chunk_text("  \n\t ") == []
    assert chunk_text("A page.", page_number=3)[0].page_number == 3


@pytest.mark.parametrize(
    ("chunk_size", "overlap"),
    [(0, 0), (10, -1), (10, 10)],
)
def test_chunker_rejects_invalid_sizes(chunk_size: int, overlap: int) -> None:
    """Invalid chunk configuration should fail clearly."""
    with pytest.raises(ValueError):
        chunk_text("some content", chunk_size=chunk_size, overlap=overlap)
