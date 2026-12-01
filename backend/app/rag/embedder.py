"""Sentence-transformer embedding interface and local implementation."""

from abc import ABC, abstractmethod


class Embedder(ABC):
    """Synchronous interface for creating normalized dense text vectors."""

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Return one vector per text."""

    def embed_query(self, text: str) -> list[float]:
        """Embed one query using the same encoder as documents."""
        return self.embed_documents([text])[0]


class SentenceTransformerEmbedder(Embedder):
    """Local BGE embedding model, loaded lazily on the first request."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model: object | None = None

    def _load_model(self) -> object:
        """Load the heavyweight CPU/GPU model only when embedding is requested."""
        if self._model is None:
            # Why sentence-transformers? It provides the exact pretrained BGE
            # encoder locally and emits 384-dimensional vectors for pgvector.
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Encode texts and normalize vectors for cosine similarity."""
        if not texts:
            return []
        model = self._load_model()
        vectors = model.encode(  # type: ignore[attr-defined]
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return vectors.tolist()
