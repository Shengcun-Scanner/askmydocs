"""Async language-model provider interface with Ollama and Groq implementations."""

import json
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

# Why HTTPX? Its async client supports streamed HTTP responses without blocking
# FastAPI's event loop, and works for both local Ollama and Groq's compatible API.
import httpx

from app.config import get_settings
from app.exceptions import LLMProviderError


class LLMProvider(ABC):
    """Provider-neutral interface for asynchronously streaming generated text."""

    @abstractmethod
    async def stream(self, prompt: str) -> AsyncIterator[str]:
        """Yield answer text fragments."""


class OllamaProvider(LLMProvider):
    """Use Ollama's local chat API with the configured model."""

    def __init__(self, base_url: str, model: str, timeout: float = 180.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def stream(self, prompt: str) -> AsyncIterator[str]:
        """Stream response fragments from Ollama."""
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream(
                    "POST", f"{self.base_url}/api/chat", json=payload
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        event = json.loads(line)
                        content = event.get("message", {}).get("content", "")
                        if content:
                            yield content
        except (httpx.HTTPError, KeyError, json.JSONDecodeError) as exc:
            raise LLMProviderError(f"Ollama request failed: {exc}") from exc


class GroqProvider(LLMProvider):
    """Use Groq's OpenAI-compatible chat-completions streaming endpoint."""

    def __init__(self, api_key: str, model: str, timeout: float = 90.0) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    async def stream(self, prompt: str) -> AsyncIterator[str]:
        """Stream content deltas from Groq."""
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream(
                    "POST",
                    "https://api.groq.com/openai/v1/chat/completions",
                    json=payload,
                    headers=headers,
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        data = line[6:]
                        if data == "[DONE]":
                            break
                        event = json.loads(data)
                        content = event["choices"][0]["delta"].get("content", "")
                        if content:
                            yield content
        except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError) as exc:
            raise LLMProviderError(f"Groq request failed: {exc}") from exc


class FallbackLLMProvider(LLMProvider):
    """Try local Ollama first, then Groq if the primary fails before output."""

    def __init__(self, primary: LLMProvider, fallback: LLMProvider | None) -> None:
        self.primary = primary
        self.fallback = fallback

    async def stream(self, prompt: str) -> AsyncIterator[str]:
        """Stream from the primary, falling back only before any text is emitted."""
        emitted = False
        try:
            async for part in self.primary.stream(prompt):
                emitted = True
                yield part
        except LLMProviderError:
            if emitted or self.fallback is None:
                raise
            async for part in self.fallback.stream(prompt):
                yield part


def build_llm_provider() -> LLMProvider:
    """Build Ollama-first generation with optional Groq fallback."""
    settings = get_settings()
    api_key = settings.groq_api_key.get_secret_value()
    fallback = GroqProvider(api_key, settings.groq_model) if api_key else None
    if settings.llm_provider == "groq":
        if fallback is None:
            raise LLMProviderError("GROQ_API_KEY is required when LLM_PROVIDER=groq")
        return FallbackLLMProvider(fallback, None)
    if settings.llm_provider == "ollama":
        primary = OllamaProvider(settings.ollama_base_url, settings.ollama_model)
        return FallbackLLMProvider(primary, fallback)
    raise LLMProviderError(f"Unsupported LLM_PROVIDER: {settings.llm_provider}")
