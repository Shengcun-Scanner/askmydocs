"""Prompt construction with stable inline source labels."""

from app.rag.vector_store import RetrievedChunk


def build_prompt(question: str, chunks: list[RetrievedChunk]) -> str:
    """Build a bounded grounding prompt whose citation labels map to sources."""
    if not chunks:
        context = "(No relevant passages were found.)"
    else:
        context = "\n\n".join(
            f"[{index}] Source: {chunk.filename}, chunk {chunk.chunk_index}"
            f"{f', page {chunk.page_number}' if chunk.page_number is not None else ''}\n"
            f"{chunk.text}"
            for index, chunk in enumerate(chunks, start=1)
        )
    return (
        "You are AskMyDocs, a careful document question-answering assistant. "
        "Answer using only the supplied CONTEXT. Cite every factual claim with "
        "the matching bracketed source label, such as [1]. If the context does "
        "not support an answer, say that the documents do not provide enough "
        "information. Never invent a citation or claim.\n\n"
        f"CONTEXT:\n{context}\n\nQUESTION:\n{question}\n\nANSWER:"
    )
