"""Password and bearer-token security helpers."""

from uuid import uuid4

import pytest

from app.auth import create_access_token, decode_access_token, hash_password, verify_password


def test_password_hash_verifies_without_exposing_plaintext() -> None:
    """Password storage should be one-way and verify the original password."""
    password = "correct horse battery staple"
    password_hash = hash_password(password)
    assert password_hash != password
    assert verify_password(password, password_hash)
    assert not verify_password("incorrect", password_hash)


def test_jwt_round_trip_and_invalid_token() -> None:
    """A valid token identifies its subject and malformed tokens are rejected."""
    user_id = uuid4()
    assert decode_access_token(create_access_token(user_id)) == user_id
    with pytest.raises(ValueError):
        decode_access_token("not-a-token")


@pytest.mark.asyncio
async def test_rate_limit_returns_clear_error(api_client, monkeypatch) -> None:
    """The configured fixed-window threshold is enforced at the HTTP layer."""
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "rate_limit_per_minute", 1)

    first = await api_client.get("/eval/summary")
    second = await api_client.get("/eval/summary")

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.json()["error"] == "rate_limit_exceeded"
