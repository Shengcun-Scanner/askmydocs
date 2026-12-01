"""Validated application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

# Why pydantic-settings? It maps environment variables into a validated,
# typed configuration object and keeps secrets and deployment settings out of code.
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration; environment variables take precedence."""

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "AskMyDocs"
    app_secret_key: SecretStr = SecretStr("change-me-to-a-random-secret-at-least-32-characters")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=60, gt=0)
    database_url: str = "postgresql+asyncpg://askmydocs:askmydocs@localhost:5432/askmydocs"
    redis_url: str = "redis://localhost:6379/0"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "llama-3.1-8b-instant"
    llm_provider: str = "ollama"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    reranker_model: str = "BAAI/bge-reranker-base"
    top_k_retrieve: int = Field(default=20, gt=0)
    top_k_rerank: int = Field(default=5, gt=0)
    chunk_size: int = Field(default=800, gt=0)
    chunk_overlap: int = Field(default=120, ge=0)
    langfuse_public_key: str = ""
    langfuse_secret_key: SecretStr = SecretStr("")
    langfuse_host: str = "https://cloud.langfuse.com"
    rate_limit_per_minute: int = Field(default=60, gt=0)
    upload_dir: Path = Path("uploads")
    max_upload_mb: int = Field(default=20, gt=0)
    cors_origins: list[str] = ["http://localhost:8000", "http://127.0.0.1:8000"]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """Accept either a comma-separated environment value or a list."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("chunk_overlap")
    @classmethod
    def overlap_must_be_less_than_chunk_size(cls, value: int, info: object) -> int:
        """Reject overlap settings that would prevent forward progress."""
        chunk_size = getattr(info, "data", {}).get("chunk_size", 0)
        if chunk_size and value >= chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return one immutable-by-convention settings snapshot per process."""
    return Settings()
