"""Structured request telemetry and optional Langfuse generation traces."""

import asyncio
from uuid import UUID

import structlog

from app.config import get_settings

logger = structlog.get_logger(__name__)


class LangfuseObserver:
    """Optional trace sink that records metadata, never document contents."""

    def __init__(self, public_key: str, secret_key: str, host: str) -> None:
        # Why Langfuse? It records trace metadata and model-generation timings,
        # helping compare retrieval changes without building a custom dashboard.
        from langfuse import Langfuse

        self._client = Langfuse(public_key=public_key, secret_key=secret_key, host=host)

    async def record_generation(
        self, user_id: UUID, model: str, chunk_count: int, elapsed_ms: float
    ) -> None:
        """Record privacy-conscious generation metadata outside the event loop."""
        await asyncio.to_thread(
            self._record_generation_sync,
            str(user_id),
            model,
            chunk_count,
            elapsed_ms,
        )

    def _record_generation_sync(
        self, user_id: str, model: str, chunk_count: int, elapsed_ms: float
    ) -> None:
        """Submit one metadata-only trace using the synchronous SDK."""
        trace = self._client.trace(
            name="document-question-answer",
            user_id=user_id,
            metadata={"retrieved_chunk_count": chunk_count},
        )
        trace.generation(
            name="llm-generation",
            model=model,
            metadata={"elapsed_ms": elapsed_ms},
        )
        self._client.flush()


def build_observer() -> LangfuseObserver | None:
    """Build tracing only when both credentials are explicitly configured."""
    settings = get_settings()
    secret = settings.langfuse_secret_key.get_secret_value()
    if not settings.langfuse_public_key or not secret:
        logger.info("langfuse.disabled")
        return None
    return LangfuseObserver(
        settings.langfuse_public_key,
        secret,
        settings.langfuse_host,
    )
