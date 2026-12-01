"""Ingestion and cache-backed query embedding orchestration."""

from uuid import uuid4

import pytest

from app.rag.pipeline import RAGPipeline


class FakeCache:
    """In-memory test cache for query-vector reuse."""

    def __init__(self):
        self.values = {}

    async def get(self, key):
        return self.values.get(key)

    async def set(self, key, value, ttl_seconds):
        self.values[key] = value

    async def delete(self, key):
        self.values.pop(key, None)


class FakeEmbedder:
    """Predictable CPU embedder for pipeline unit tests."""

    def embed_documents(self, texts):
        return [[float(len(text))] * 384 for text in texts]

    def embed_query(self, text):
        return [float(len(text))] * 384


class FakeStore:
    """Capture ingestion payloads and return no search hits."""

    def __init__(self):
        self.saved = None

    async def add_chunks(self, document_id, texts, embeddings, page_numbers):
        self.saved = (document_id, texts, embeddings, page_numbers)

    async def search(self, _owner_id, _embedding, _limit):
        return []

    async def delete_document_chunks(self, _document_id):
        return None


class FakeBM25:
    """Return no lexical search matches."""

    async def search(self, _owner_id, _query, _limit):
        return []


class FakeReranker:
    """Preserve candidates without model inference."""

    def rerank(self, _query, chunks, limit):
        return chunks[:limit]


class FakeLLM:
    """Emit one deterministic answer fragment."""

    async def stream(self, _prompt):
        yield "No evidence was found."


@pytest.mark.asyncio
async def test_ingest_chunks_and_persists_page_metadata() -> None:
    """Ingestion embeds chunks in a batch and preserves their source pages."""
    store = FakeStore()
    pipeline = RAGPipeline(
        FakeEmbedder(), store, FakeBM25(), FakeReranker(), FakeLLM(), FakeCache()
    )
    document_id = uuid4()

    count = await pipeline.ingest(document_id, [(7, "A short source passage.")])

    assert count == 1
    assert store.saved[0] == document_id
    assert store.saved[1] == ["A short source passage."]
    assert store.saved[3] == [7]


@pytest.mark.asyncio
async def test_retrieve_caches_query_embedding() -> None:
    """Repeated question embedding is reused from the injected cache."""
    cache = FakeCache()
    store = FakeStore()
    pipeline = RAGPipeline(FakeEmbedder(), store, FakeBM25(), FakeReranker(), FakeLLM(), cache)
    user_id = uuid4()

    await pipeline.retrieve(user_id, "same question")
    cache_values_after_first = dict(cache.values)
    await pipeline.retrieve(user_id, "same question")

    assert len(cache.values) == 1
    assert cache.values == cache_values_after_first


@pytest.mark.asyncio
async def test_answer_returns_text_and_evidence() -> None:
    """Answer result contains generated text and the selected citation passages."""
    pipeline = RAGPipeline(
        FakeEmbedder(), FakeStore(), FakeBM25(), FakeReranker(), FakeLLM(), FakeCache()
    )
    result = await pipeline.answer(uuid4(), "question")
    assert result.answer == "No evidence was found."
    assert result.citations == []
