"""Reciprocal-rank fusion behavior."""

from uuid import uuid4

from app.rag.hybrid import reciprocal_rank_fusion
from app.rag.vector_store import RetrievedChunk


def _chunk(identifier, text="passage"):
    return RetrievedChunk(
        chunk_id=identifier,
        document_id=uuid4(),
        filename="doc.txt",
        chunk_index=0,
        page_number=None,
        text=text,
        score=0.0,
    )


def test_rrf_deduplicates_and_rewards_cross_retriever_agreement() -> None:
    """A passage ranked by both methods should rise above single-list results."""
    shared, vector_only, keyword_only = uuid4(), uuid4(), uuid4()
    fused = reciprocal_rank_fusion(
        [[_chunk(shared), _chunk(vector_only)], [_chunk(shared), _chunk(keyword_only)]]
    )

    assert [item.chunk_id for item in fused] == [shared, vector_only, keyword_only]


def test_rrf_empty_input_is_empty() -> None:
    """No retrieval results should remain an empty list."""
    assert reciprocal_rank_fusion([[], []]) == []
