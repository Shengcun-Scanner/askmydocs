"""Pydantic request and response models for the public API."""

from datetime import datetime
from uuid import UUID

# Why Pydantic v2? FastAPI uses it to validate input at the API boundary and
# serialize typed response objects consistently.
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    """Registration request."""

    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class UserLogin(BaseModel):
    """Login request."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserRead(BaseModel):
    """Public user information."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    created_at: datetime


class TokenResponse(BaseModel):
    """Bearer access token response."""

    access_token: str
    token_type: str = "bearer"


class DocumentRead(BaseModel):
    """Document metadata response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    content_type: str
    status: str
    created_at: datetime


class ChatRequest(BaseModel):
    """Question submitted to the retrieval-augmented chat endpoint."""

    question: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None


class Citation(BaseModel):
    """A source passage supporting an answer."""

    document_id: UUID
    filename: str
    chunk_id: UUID
    chunk_index: int
    page_number: int | None = None
    text: str
    score: float


class ChatResponse(BaseModel):
    """Non-streaming chat response shape, also used in API documentation."""

    answer: str
    citations: list[Citation]
    conversation_id: UUID


class HealthResponse(BaseModel):
    """Liveness response."""

    status: str = "ok"
