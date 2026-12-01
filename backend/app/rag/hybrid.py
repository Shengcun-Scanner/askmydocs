"""Reciprocal-rank fusion for vector and lexical retrieval results."""

from uuid import UUID

from app.rag.bm25 import BM25Retriever
from app.rag.vector_store import RetrievedChunk, VectorStore


def reciprocal_rank_fusion(
    result_lists: list[list[RetrievedChunk]], k: int = 60
) -> list[RetrievedChunk]:
    """Merge ranked lists by reciprocal rank, deduplicating on chunk identifier."""
    fused: dict[UUID, tuple[float, RetrievedChunk]] = {}
    for results in result_lists:
        for rank, chunk in enumerate(results, start=1):
            score, _ = fused.get(chunk.chunk_id, (0.0, chunk))
            fused[chunk.chunk_id] = (score + 1.0 / (k + rank), chunk)
    return [chunk for _, chunk in sorted(fused.values(), key=lambda item: item[0], reverse=True)]


class HybridRetriever:
    """Combine embedding and PostgreSQL full-text results using RRF."""

    def __init__(self, vector_store: VectorStore, bm25: BM25Retriever) -> None:
        self.vector_store = vector_store
        self.bm25 = bm25

    async def search(
        self,
        owner_id: UUID,
        query: str,
        query_embedding: list[float],
        limit: int,
    ) -> list[RetrievedChunk]:
        """Retrieve both modalities sequentially on a shared DB session."""
        # A SQLAlchemy AsyncSession is not safe for concurrent operations, so
        # these two inexpensive queries intentionally share one sequential flow.
        vector_results = await self.vector_store.search(owner_id, query_embedding, limit)
        keyword_results = await self.bm25.search(owner_id, query, limit)
        return reciprocal_rank_fusion([vector_results, keyword_results])[:limit]
