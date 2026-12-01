"""Document upload, listing, and deletion endpoints."""

import asyncio
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

# Why aiofiles? Uploads can be written without blocking the async request loop
# while each file is persisted to the configured local storage directory.
import aiofiles
import aiofiles.os
from fastapi import APIRouter, File, UploadFile, status
from sqlalchemy import select

from app.config import get_settings
from app.deps import CurrentUser, DbSession, PipelineDependency
from app.exceptions import DocumentProcessingError, NotFoundError, UnsupportedDocumentError
from app.models import Document
from app.rag.loader import SUPPORTED_EXTENSIONS, load_document
from app.schemas import DocumentRead

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    user: CurrentUser,
    session: DbSession,
    pipeline: PipelineDependency,
    file: Annotated[UploadFile, File()],
) -> Document:
    """Store, extract, and index one supported document."""
    settings = get_settings()
    filename = Path(file.filename or "upload").name
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise UnsupportedDocumentError("Only .txt, .md, and .pdf files are supported")
    content = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise DocumentProcessingError(f"Upload exceeds the {settings.max_upload_mb} MB limit")

    await aiofiles.os.makedirs(settings.upload_dir, exist_ok=True)
    destination = settings.upload_dir / f"{uuid4()}{suffix}"
    async with aiofiles.open(destination, "wb") as uploaded_file:
        await uploaded_file.write(content)

    document = Document(
        owner_id=user.id,
        filename=filename[:255],
        content_type=file.content_type or "application/octet-stream",
        storage_path=str(destination),
        status="processing",
    )
    session.add(document)
    await session.commit()
    await session.refresh(document)

    try:
        pages = await asyncio.to_thread(load_document, destination)
        chunk_count = await pipeline.ingest(document.id, pages)
        if chunk_count == 0:
            raise DocumentProcessingError("The uploaded document contains no extractable text")
        document.status = "ready"
        await session.commit()
    except DocumentProcessingError:
        document.status = "failed"
        await session.commit()
        raise
    except (OSError, ValueError) as exc:
        document.status = "failed"
        await session.commit()
        raise DocumentProcessingError("The document could not be extracted or indexed") from exc
    return document


@router.get("", response_model=list[DocumentRead])
async def list_documents(user: CurrentUser, session: DbSession) -> list[Document]:
    """List only documents owned by the authenticated user."""
    result = await session.scalars(
        select(Document).where(Document.owner_id == user.id).order_by(Document.created_at.desc())
    )
    return list(result.all())


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> None:
    """Delete an owned document and its related chunks."""
    document = await session.scalar(
        select(Document).where(Document.id == document_id, Document.owner_id == user.id)
    )
    if document is None:
        raise NotFoundError("Document not found")
    stored_path = Path(document.storage_path)
    try:
        await aiofiles.os.remove(stored_path)
    except FileNotFoundError:
        pass
    await session.delete(document)
    await session.commit()
