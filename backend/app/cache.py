"""Redis-backed async cache interface."""

from abc import ABC, abstractmethod

# Why redis-py asyncio? It provides non-blocking Redis operations for caching
# query embeddings while keeping cache access out of synchronous API code.
from redis.asyncio import Redis


class Cache(ABC):
    """Minimal async string cache contract."""

    @abstractmethod
    async def get(self, key: str) -> str | None:
        """Return a cached string, or None when the key is absent."""

    @abstractmethod
    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """Store a string with a finite expiration."""

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete a cached value."""


class RedisCache(Cache):
    """Cache implementation backed by an injected async Redis client."""

    def __init__(self, client: Redis) -> None:
        self.client = client

    async def get(self, key: str) -> str | None:
        """Read a string value from Redis."""
        return await self.client.get(key)

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """Write a string value with expiration."""
        await self.client.set(key, value, ex=ttl_seconds)

    async def delete(self, key: str) -> None:
        """Remove a string value from Redis."""
        await self.client.delete(key)
