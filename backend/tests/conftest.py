"""Shared async API test fixtures and lightweight dependency fakes."""

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
import pytest_asyncio

# Why HTTPX AsyncClient? It drives the ASGI app in-process, so tests exercise
# actual FastAPI request handling without binding a network port.
from httpx import ASGITransport, AsyncClient

from app.config import get_settings
from app.db import get_db
from app.deps import get_current_user, get_pipeline
from app.main import app
from app.models import Conversation, Document, Message, User


class FakeSession:
    """Small async-session substitute for endpoint contract tests."""

    def __init__(self) -> None:
        self.added: list[object] = []

    def add(self, instance: object) -> None:
        if isinstance(instance, (Conversation, Document, Message)):
            if instance.id is None:
                instance.id = uuid4()
            if instance.created_at is None:
                instance.created_at = datetime.now(UTC)
        self.added.append(instance)

    def add_all(self, instances: list[object]) -> None:
        for instance in instances:
            self.add(instance)

    async def scalar(self, _statement: object) -> None:
        return None

    async def scalars(self, _statement: object) -> SimpleNamespace:
        return SimpleNamespace(all=lambda: [])

    async def flush(self) -> None:
        for instance in self.added:
            if isinstance(instance, (Conversation, Document, Message)) and instance.id is None:
                instance.id = uuid4()

    async def commit(self) -> None:
        await self.flush()

    async def refresh(self, _instance: object) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def delete(self, _instance: object) -> None:
        return None


class FakeCache:
    """In-memory test cache implementing the production cache contract."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self.values[key] = value

    async def delete(self, key: str) -> None:
        self.values.pop(key, None)


class FakeRedis:
    """In-memory fixed-window counter used by the API middleware."""

    def __init__(self) -> None:
        self.counters: dict[str, int] = {}

    async def incr(self, key: str) -> int:
        self.counters[key] = self.counters.get(key, 0) + 1
        return self.counters[key]

    async def expire(self, _key: str, _seconds: int) -> None:
        return None


class FakePipeline:
    """Deterministic RAG pipeline fake for API tests."""

    async def ingest(self, _document_id: object, _pages: object) -> int:
        return 1

    async def stream_answer(self, _owner_id: object, _question: str):
        yield "token", "Grounded"
        yield "citations", []


@pytest.fixture
def fake_session() -> FakeSession:
    """Provide an isolated fake database session."""
    return FakeSession()


@pytest.fixture
def user() -> User:
    """Provide one authenticated user."""
    return User(
        id=uuid4(),
        email="reader@example.com",
        password_hash="not-used-by-api-tests",
        created_at=datetime.now(UTC),
    )


@pytest_asyncio.fixture
async def api_client(fake_session: FakeSession, user: User, tmp_path, monkeypatch):
    """Provide an authenticated ASGI client with isolated dependencies."""
    settings = get_settings()
    monkeypatch.setattr(settings, "upload_dir", tmp_path / "uploads")

    async def override_db():
        yield fake_session

    async def override_user():
        return user

    async def override_pipeline():
        return FakePipeline()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user
    app.dependency_overrides[get_pipeline] = override_pipeline
    app.state.cache = FakeCache()
    app.state.redis = FakeRedis()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
