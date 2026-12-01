"""Async SQLAlchemy engine and session dependency."""

# Why SQLAlchemy 2.0 async? It provides typed ORM mappings and non-blocking
# database I/O, so concurrent API requests do not block on PostgreSQL calls.
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings

settings = get_settings()
engine = create_async_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base class for SQLAlchemy declarative models."""


async def get_db() -> AsyncSession:
    """Yield a request-scoped database session and close it afterward."""
    async with SessionLocal() as session:
        yield session


async def dispose_engine() -> None:
    """Dispose pooled database connections during application shutdown."""
    await engine.dispose()
