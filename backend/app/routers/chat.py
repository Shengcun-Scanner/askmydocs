"""SSE chat endpoint with inline source metadata."""

import json
import time
from collections.abc import AsyncIterator

import structlog
from fastapi import APIRouter

# Why StreamingResponse? It streams server-sent events incrementally so clients
# can show answer tokens and citations without waiting for full generation.
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.deps import CurrentUser, DbSession, PipelineDependency
from app.exceptions import LLMProviderError, NotFoundError
from app.models import Conversation, Message
from app.observability import LangfuseObserver
from app.schemas import ChatRequest

router = APIRouter(prefix="/chat", tags=["chat"])
logger = structlog.get_logger(__name__)


@router.post("")
async def chat(
    payload: ChatRequest,
    user: CurrentUser,
    session: DbSession,
    pipeline: PipelineDependency,
) -> StreamingResponse:
    """Stream answer fragments, citations, and a final conversation identifier."""
    if payload.conversation_id is None:
        conversation = Conversation(owner_id=user.id, title=payload.question[:80])
        session.add(conversation)
        await session.flush()
    else:
        conversation = await session.scalar(
            select(Conversation).where(
                Conversation.id == payload.conversation_id,
                Conversation.owner_id == user.id,
            )
        )
        if conversation is None:
            raise NotFoundError("Conversation not found")
    conversation_id = conversation.id
    session.add(Message(conversation_id=conversation_id, role="user", content=payload.question))
    await session.commit()

    async def event_stream() -> AsyncIterator[str]:
        """Encode pipeline output as SSE and persist the completed assistant turn."""
        answer_parts: list[str] = []
        citations = []
        started = time.perf_counter()
        try:
            async for event_type, value in pipeline.stream_answer(user.id, payload.question):
                if event_type == "token":
                    answer_parts.append(str(value))
                    yield f"event: token\ndata: {json.dumps({'text': value})}\n\n"
                else:
                    citations = value
                    citation_payload = [
                        {
                            "document_id": str(item.document_id),
                            "filename": item.filename,
                            "chunk_id": str(item.chunk_id),
                            "chunk_index": item.chunk_index,
                            "page_number": item.page_number,
                            "text": item.text,
                            "score": item.score,
                        }
                        for item in citations
                    ]
                    yield f"event: citations\ndata: {json.dumps(citation_payload)}\n\n"
            answer = "".join(answer_parts)
            session.add(
                Message(
                    conversation_id=conversation_id,
                    role="assistant",
                    content=answer,
                    citations=json.dumps(
                        [
                            {
                                "document_id": str(item.document_id),
                                "chunk_id": str(item.chunk_id),
                                "chunk_index": item.chunk_index,
                            }
                            for item in citations
                        ]
                    ),
                )
            )
            await session.commit()
            observer: LangfuseObserver | None = getattr(pipeline, "observer", None)
            if observer is not None:
                await observer.record_generation(
                    user.id,
                    pipeline.llm.__class__.__name__,
                    len(citations),
                    (time.perf_counter() - started) * 1000,
                )
            yield f"event: done\ndata: {json.dumps({'conversation_id': str(conversation_id)})}\n\n"
        except LLMProviderError:
            logger.exception(
                "chat.stream_failed",
                user_id=str(user.id),
                conversation_id=str(conversation_id),
            )
            yield f"event: error\ndata: {json.dumps({'detail': 'Answer generation failed'})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
