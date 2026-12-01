"""FastAPI dependencies shared by routers."""

from typing import Annotated
from uuid import UUID

# Why FastAPI dependencies? They provide request-scoped authentication and
# resources, and make those boundaries straightforward to override in tests.
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import decode_access_token
from app.cache import Cache
from app.db import get_db
from app.exceptions import AuthenticationError
from app.models import User
from app.rag.bm25 import BM25Retriever
from app.rag.pipeline import RAGPipeline
from app.rag.vector_store import PgVectorStore

bearer_scheme = HTTPBearer(auto_error=False)
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: DbSession,
) -> User:
    """Resolve the authenticated user or raise a typed authentication error."""
    if credentials is None:
        raise AuthenticationError("A bearer token is required")
    try:
        user_id: UUID = decode_access_token(credentials.credentials)
    except (ValueError, TypeError) as exc:
        raise AuthenticationError("Invalid bearer token") from exc

    user = await session.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise AuthenticationError("Invalid bearer token")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_cache(request: Request) -> Cache:
    """Return the cache adapter created by the application lifespan."""
    return request.app.state.cache


async def get_pipeline(
    request: Request,
    session: DbSession,
) -> RAGPipeline:
    """Create a pipeline bound to this request's database session."""
    return RAGPipeline(
        embedder=request.app.state.embedder,
        vector_store=PgVectorStore(session),
        bm25=BM25Retriever(session),
        reranker=request.app.state.reranker,
        llm=request.app.state.llm,
        cache=request.app.state.cache,
        observer=request.app.state.observer,
    )


PipelineDependency = Annotated[RAGPipeline, Depends(get_pipeline)]
