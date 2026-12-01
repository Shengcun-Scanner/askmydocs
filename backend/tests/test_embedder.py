"""Embedding adapter behavior without loading network model weights."""

import numpy as np

from app.rag.embedder import SentenceTransformerEmbedder


class FakeEncoder:
    """Minimal object matching the encode method used by the adapter."""

    def encode(self, texts, **_kwargs):
        return np.array([[float(index) for index in range(384)] for _ in texts])


def test_embedder_returns_one_384_dimension_vector_per_text() -> None:
    """Adapter forwards text batches to its loaded encoder."""
    embedder = SentenceTransformerEmbedder("unused-in-test")
    embedder._model = FakeEncoder()

    vectors = embedder.embed_documents(["first", "second"])

    assert len(vectors) == 2
    assert all(len(vector) == 384 for vector in vectors)


def test_embedder_empty_batch_does_not_load_model() -> None:
    """Empty input is cheap and does not initialize the model."""
    embedder = SentenceTransformerEmbedder("unused-in-test")
    assert embedder.embed_documents([]) == []
    assert embedder._model is None
