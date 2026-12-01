"""PostgreSQL full-text keyword retrieval."""

from uuid import UUID

# Why PostgreSQL full-text search? It gives a lexical retrieval channel without
# an extra search service, useful for exact names and terms embeddings may miss.
from sqlalchemy import Float, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chunk, Document
from app.rag.vector_store import RetrievedChunk


class BM25Retriever:
    """Rank owner-visible passages using PostgreSQL's English text search."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def search(self, owner_id: UUID, query: str, limit: int) -> list[RetrievedChunk]:
        """Return matching passages ordered by PostgreSQL lexical rank."""
        vector = func.to_tsvector("english", Chunk.text)
        query_vector = func.websearch_to_tsquery("english", query)
        rank = cast(func.ts_rank_cd(vector, query_vector), Float)
        statement = (
            select(Chunk, Document.filename, rank.label("rank"))
            .join(Document, Chunk.document_id == Document.id)
            .where(
                Document.owner_id == owner_id,
                Document.status == "ready",
                vector.op("@@")(query_vector),
            )
            .order_by(rank.desc())
            .limit(limit)
        )
        rows = (await self.session.execute(statement)).all()
        return [
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                filename=filename,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                text=chunk.text,
                score=float(rank_score),
            )
            for chunk, filename, rank_score in rows
        ]
