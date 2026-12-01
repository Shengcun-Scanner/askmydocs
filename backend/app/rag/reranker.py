"""Cross-encoder reranker interface and local BGE implementation."""

from abc import ABC, abstractmethod

from app.rag.vector_store import RetrievedChunk


class Reranker(ABC):
    """Synchronous interface for relevance-scoring retrieved passages."""

    @abstractmethod
    def rerank(self, query: str, chunks: list[RetrievedChunk], limit: int) -> list[RetrievedChunk]:
        """Return passages in descending query relevance."""


class CrossEncoderReranker(Reranker):
    """Local BGE cross-encoder, loaded on its first reranking request."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model: object | None = None

    def _load_model(self) -> object:
        """Load the cross encoder lazily to keep health and auth startup light."""
        if self._model is None:
            # Why sentence-transformers CrossEncoder? It jointly scores query
            # and passage text, improving ordering after the cheaper retrieval stage.
            from sentence_transformers import CrossEncoder

            self._model = CrossEncoder(self.model_name)
        return self._model

    def rerank(self, query: str, chunks: list[RetrievedChunk], limit: int) -> list[RetrievedChunk]:
        """Score query-passage pairs and return the highest-scoring passages."""
        if not chunks:
            return []
        model = self._load_model()
        scores = model.predict(  # type: ignore[attr-defined]
            [(query, chunk.text) for chunk in chunks],
            show_progress_bar=False,
        )
        ranked = [(float(score), chunk) for score, chunk in zip(scores, chunks, strict=True)]
        return [
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                document_id=chunk.document_id,
                filename=chunk.filename,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                text=chunk.text,
                score=score,
            )
            for score, chunk in sorted(ranked, key=lambda item: item[0], reverse=True)[:limit]
        ]
