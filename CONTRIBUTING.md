# Contributing

Thanks for helping improve AskMyDocs. Keep changes focused and avoid adding
frameworks that replace the documented stack.

## Development setup

Use Python 3.11, PostgreSQL 16 with pgvector, and Redis 7. Copy `.env.example`
to `.env`, replace the JWT secret, and install the backend in editable mode:

```bash
python -m venv .venv
python -m pip install -e "backend[dev]"
docker compose up -d db redis
cd backend
alembic upgrade head
cd ..
```

## Before opening a pull request

```bash
pytest
ruff check backend
ruff format --check backend
```

Add focused tests for behavior changes. Do not commit credentials, uploaded
documents, model artifacts, or generated evaluation output. Document changes
that affect setup or public API behavior. Keep async I/O asynchronous and
perform CPU-heavy model inference outside the event loop.

## Pull requests

Use the pull request template. Explain the problem, summarize the solution,
include validation results, and call out any migration or environment changes.
