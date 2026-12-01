"""FastAPI application factory and process lifecycle hooks."""

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

# Why structlog? Structured JSON logs are greppable in production and play
# nicely with log aggregators (Datadog, Grafana Loki, CloudWatch).
import structlog

# Why FastAPI? Its ASGI request handling, dependency system, and OpenAPI
# support fit an async Python API while keeping the route layer explicit.
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# Why Redis asyncio client? Redis is an external I/O dependency; its async
# API keeps startup, request caching, and shutdown from blocking the loop.
from redis.asyncio import Redis
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from app.cache import RedisCache
from app.config import get_settings
from app.db import dispose_engine
from app.exceptions import AppError
from app.logging import configure_logging
from app.observability import build_observer
from app.rag.embedder import SentenceTransformerEmbedder
from app.rag.llm import build_llm_provider
from app.rag.reranker import CrossEncoderReranker
from app.routers import auth, chat, documents, eval
from app.schemas import HealthResponse

logger = structlog.get_logger(__name__)
settings = get_settings()

_frontend_candidates = [
    Path(__file__).resolve().parent.parent.parent / "frontend",
    Path(__file__).resolve().parent.parent / "frontend",
    Path("/frontend"),
]
frontend_dir = next(
    (p for p in _frontend_candidates if p.exists()),
    _frontend_candidates[0],  # fallback — mount will be skipped below
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Configure process services and release pooled resources at shutdown."""
    configure_logging()
    redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    app.state.redis = redis_client
    app.state.cache = RedisCache(redis_client)
    app.state.embedder = SentenceTransformerEmbedder(settings.embedding_model)
    app.state.reranker = CrossEncoderReranker(settings.reranker_model)
    app.state.llm = build_llm_provider()
    app.state.observer = build_observer()
    yield
    await redis_client.aclose()
    await dispose_engine()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def enforce_rate_limit(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """Apply a fixed-window per-client request limit using Redis counters."""
    path = request.url.path
    rate_limited_paths = ("/auth", "/documents", "/chat", "/eval")
    is_api_request = any(
        path == prefix or path.startswith(f"{prefix}/") for prefix in rate_limited_paths
    )
    if not is_api_request or (path == "/chat" and request.method == "GET") or path == "/health":
        return await call_next(request)
    redis_client = request.app.state.redis
    client_host = request.client.host if request.client is not None else "unknown"
    minute = int(time.time() // 60)
    key = f"rate-limit:{client_host}:{minute}"
    request_count = await redis_client.incr(key)
    if request_count == 1:
        await redis_client.expire(key, 120)
    if request_count > settings.rate_limit_per_minute:
        return JSONResponse(
            status_code=429,
            content={"error": "rate_limit_exceeded", "detail": "Too many requests"},
            headers={"Retry-After": "60"},
        )
    return await call_next(request)


@app.exception_handler(AppError)
async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    """Return a consistent public error shape for known application failures."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.code, "detail": exc.message},
        headers={"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None,
    )


app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(eval.router)
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")
    logger.info("Serving frontend from %s", frontend_dir)
else:
    logger.warning(
        "Frontend directory not found; tried %s. /static disabled.",
        [str(p) for p in _frontend_candidates],
    )


@app.get("/", include_in_schema=False)
async def frontend_home() -> FileResponse:
    """Serve the static sign-in page."""
    return FileResponse(frontend_dir / "index.html")


@app.get("/chat", include_in_schema=False)
async def frontend_chat() -> FileResponse:
    """Serve the static authenticated workspace page."""
    return FileResponse(frontend_dir / "chat.html")


@app.get("/health", response_model=HealthResponse, tags=["health"])
async def health() -> HealthResponse:
    """Return a lightweight liveness check without requiring backing services."""
    return HealthResponse()
