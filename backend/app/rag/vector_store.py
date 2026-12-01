"""pgvector-backed vector retrieval interface."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

# Why pgvector with SQLAlchemy? It supports indexed cosine-distance retrieval
# within PostgreSQL, alongside document ownership and metadata filtering.
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chunk, Document


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """A passage plus source metadata and retrieval score."""

    chunk_id: UUID
    document_id: UUID
    filename: str
    chunk_index: int
    page_number: int | None
    text: str
    score: float


class VectorStore(ABC):
    """Async interface for persisting and searching document vectors."""

    @abstractmethod
    async def add_chunks(
        self,
        document_id: UUID,
        texts: list[str],
        embeddings: list[list[float]],
        page_numbers: list[int | None],
    ) -> None:
        """Persist chunk text, source position, and embedding."""

    @abstractmethod
    async def search(
        self, owner_id: UUID, embedding: list[float], limit: int
    ) -> list[RetrievedChunk]:
        """Return nearest passages restricted to the given document owner."""

    @abstractmethod
    async def delete_document_chunks(self, document_id: UUID) -> None:
        """Delete all indexed chunks for a document."""


class PgVectorStore(VectorStore):
    """Vector store implemented using the request's SQLAlchemy session."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_chunks(
        self,
        document_id: UUID,
        texts: list[str],
        embeddings: list[list[float]],
        page_numbers: list[int | None],
    ) -> None:
        """Add aligned chunk, embedding, and source-page records."""
        if not (len(texts) == len(embeddings) == len(page_numbers)):
            raise ValueError("texts, embeddings, and page_numbers must have equal lengths")
        self.session.add_all(
            [
                Chunk(
                    document_id=document_id,
                    chunk_index=index,
                    text=text,
                    embedding=embedding,
                    page_number=page_numbers[index],
                )
                for index, (text, embedding) in enumerate(zip(texts, embeddings, strict=True))
            ]
        )
        await self.session.flush()

    async def search(
        self, owner_id: UUID, embedding: list[float], limit: int
    ) -> list[RetrievedChunk]:
        """Search only ready documents owned by the requesting user."""
        distance = Chunk.embedding.cosine_distance(embedding)
        statement = (
            select(Chunk, Document.filename, distance.label("distance"))
            .join(Document, Chunk.document_id == Document.id)
            .where(Document.owner_id == owner_id, Document.status == "ready")
            .order_by(distance)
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
                score=1.0 - float(distance_value),
            )
            for chunk, filename, distance_value in rows
        ]

    async def delete_document_chunks(self, document_id: UUID) -> None:
        """Remove indexed chunk rows for a document."""
        from sqlalchemy import delete

        await self.session.execute(delete(Chunk).where(Chunk.document_id == document_id))
