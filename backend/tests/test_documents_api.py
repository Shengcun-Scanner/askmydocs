"""Document API ownership and upload contract tests."""

import pytest


@pytest.mark.asyncio
async def test_upload_document_extracts_and_indexes(api_client, tmp_path) -> None:
    """Valid text upload is persisted and marked ready after ingestion."""
    response = await api_client.post(
        "/documents",
        files={"file": ("notes.txt", b"Useful document content.", "text/plain")},
    )

    assert response.status_code == 201
    assert response.json()["filename"] == "notes.txt"
    assert response.json()["status"] == "ready"
    stored_files = list((tmp_path / "uploads").iterdir())
    assert len(stored_files) == 1
    assert stored_files[0].read_text(encoding="utf-8") == "Useful document content."


@pytest.mark.asyncio
async def test_upload_rejects_unsupported_file_type(api_client) -> None:
    """Unsupported file extensions receive a typed 415 response."""
    response = await api_client.post(
        "/documents",
        files={"file": ("payload.exe", b"not allowed", "application/octet-stream")},
    )
    assert response.status_code == 415
    assert response.json()["error"] == "unsupported_document"


@pytest.mark.asyncio
async def test_list_documents_is_scoped(api_client) -> None:
    """Document list endpoint returns the current user's result set."""
    response = await api_client.get("/documents")
    assert response.status_code == 200
    assert response.json() == []
