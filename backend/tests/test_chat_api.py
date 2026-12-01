"""Streaming chat API contract tests."""

import pytest


@pytest.mark.asyncio
async def test_chat_streams_tokens_citations_and_completion(api_client) -> None:
    """SSE stream contains token, citations, and conversation completion events."""
    response = await api_client.post("/chat", json={"question": "What is in my document?"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: token" in response.text
    assert "Grounded" in response.text
    assert "event: citations" in response.text
    assert "event: done" in response.text
    assert "conversation_id" in response.text
