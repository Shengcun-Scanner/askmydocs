"""Persistence and result mapping for the pgvector adapter."""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.rag.vector_store import PgVectorStore


class FakeDbSession:
    """Capture writes and return a configured search result."""

    def __init__(self, rows=()) -> None:
        self.rows = rows
        self.added = []

    def add_all(self, instances) -> None:
        self.added.extend(instances)

    async def flush(self) -> None:
        return None

    async def execute(self, _statement):
        return SimpleNamespace(all=lambda: self.rows)


@pytest.mark.asyncio
async def test_add_chunks_persists_aligned_metadata() -> None:
    """Chunk text, vector, and page must remain aligned."""
    session = FakeDbSession()
    store = PgVectorStore(session)
    document_id = uuid4()
    vector = [0.0] * 384

    await store.add_chunks(document_id, ["a", "b"], [vector, vector], [1, None])

    assert [row.chunk_index for row in session.added] == [0, 1]
    assert [row.page_number for row in session.added] == [1, None]
    assert session.added[0].embedding == vector


@pytest.mark.asyncio
async def test_search_maps_distance_to_similarity_score() -> None:
    """Vector-store rows are returned with source details and cosine score."""
    chunk = SimpleNamespace(
        id=uuid4(),
        document_id=uuid4(),
        chunk_index=2,
        page_number=4,
        text="Evidence",
    )
    store = PgVectorStore(FakeDbSession([(chunk, "guide.pdf", 0.25)]))

    results = await store.search(uuid4(), [0.0] * 384, 3)

    assert len(results) == 1
    assert results[0].filename == "guide.pdf"
    assert results[0].score == 0.75


@pytest.mark.asyncio
async def test_add_chunks_rejects_misaligned_inputs() -> None:
    """Mismatched vectors or pages must not be silently truncated."""
    store = PgVectorStore(FakeDbSession())
    with pytest.raises(ValueError):
        await store.add_chunks(uuid4(), ["a"], [], [None])
