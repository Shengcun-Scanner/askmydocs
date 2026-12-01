"""Ingestion and retrieval-augmented answer orchestration."""

import asyncio
import hashlib
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import UUID

from app.cache import Cache
from app.config import get_settings
from app.observability import LangfuseObserver
from app.rag.bm25 import BM25Retriever
from app.rag.chunker import TextChunk, chunk_text
from app.rag.embedder import Embedder
from app.rag.hybrid import HybridRetriever
from app.rag.llm import LLMProvider
from app.rag.prompt import build_prompt
from app.rag.reranker import Reranker
from app.rag.vector_store import RetrievedChunk, VectorStore


@dataclass(frozen=True, slots=True)
class AnswerResult:
    """Generated answer text and its cited evidence passages."""

    answer: str
    citations: list[RetrievedChunk]


class RAGPipeline:
    """Coordinate ingestion, hybrid retrieval, reranking, and generation."""

    def __init__(
        self,
        embedder: Embedder,
        vector_store: VectorStore,
        bm25: BM25Retriever,
        reranker: Reranker,
        llm: LLMProvider,
        cache: Cache,
        observer: LangfuseObserver | None = None,
    ) -> None:
        self.embedder = embedder
        self.vector_store = vector_store
        self.bm25 = bm25
        self.reranker = reranker
        self.llm = llm
        self.cache = cache
        self.observer = observer

    async def ingest(self, document_id: UUID, pages: list[tuple[int | None, str]]) -> int:
        """Chunk, embed, and persist all extracted pages for one document."""
        settings = get_settings()
        chunks: list[TextChunk] = [
            chunk
            for page_number, text in pages
            for chunk in chunk_text(
                text,
                chunk_size=settings.chunk_size,
                overlap=settings.chunk_overlap,
                page_number=page_number,
            )
        ]
        if not chunks:
            return 0
        embeddings = await asyncio.to_thread(
            self.embedder.embed_documents, [chunk.text for chunk in chunks]
        )
        await self.vector_store.add_chunks(
            document_id,
            [chunk.text for chunk in chunks],
            embeddings,
            [chunk.page_number for chunk in chunks],
        )
        return len(chunks)

    async def retrieve(self, owner_id: UUID, question: str) -> list[RetrievedChunk]:
        """Run vector and lexical retrieval, then cross-encoder reranking."""
        settings = get_settings()
        cache_key = (
            "query-embedding:"
            + hashlib.sha256(f"{settings.embedding_model}\0{question}".encode()).hexdigest()
        )
        cached_embedding = await self.cache.get(cache_key)
        if cached_embedding is None:
            query_embedding = await asyncio.to_thread(self.embedder.embed_query, question)
            await self.cache.set(cache_key, json.dumps(query_embedding), ttl_seconds=3600)
        else:
            query_embedding = json.loads(cached_embedding)
        hybrid = HybridRetriever(self.vector_store, self.bm25)
        candidates = await hybrid.search(
            owner_id, question, query_embedding, settings.top_k_retrieve
        )
        return await asyncio.to_thread(
            self.reranker.rerank, question, candidates, settings.top_k_rerank
        )

    async def answer(self, owner_id: UUID, question: str) -> AnswerResult:
        """Generate a complete evidence-grounded answer for a question."""
        citations = await self.retrieve(owner_id, question)
        prompt = build_prompt(question, citations)
        answer_parts = [part async for part in self.llm.stream(prompt)]
        return AnswerResult(answer="".join(answer_parts), citations=citations)

    async def stream_answer(
        self, owner_id: UUID, question: str
    ) -> AsyncIterator[tuple[str, str | list[RetrievedChunk]]]:
        """Yield text fragments followed by the final citation list."""
        citations = await self.retrieve(owner_id, question)
        prompt = build_prompt(question, citations)
        async for part in self.llm.stream(prompt):
            yield "token", part
        yield "citations", citations
