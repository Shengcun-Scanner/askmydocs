# AskMyDocs

Ask questions about your documents and get grounded answers with inline source citations.

[![CI](https://github.com/<UtkarshDutta004>/AskMyDocs/actions/workflows/ci.yml/badge.svg)](https://github.com/<UtkarshDutta004>/AskMyDocs/actions/workflows/ci.yml)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## Demo
![AskMyDocs demo](docs/demo.gif)

### Screenshots

| Sign in | Chat with citations |
|---|---|
| ![Sign in](docs/screenshots/01-signin.png) | ![Chat empty](docs/screenshots/02-chat-empty.png) |

| Upload | API docs |
|---|---|
| ![Upload](docs/screenshots/03-upload.png) | ![Chat answer](docs/screenshots/04-chat-answer.png) |

| Eval dashboard | Eval dashboard |
|---|
| ![Swagger](docs/screenshots/05-api-docs.png) | ![Eval](docs/screenshots/06-eval.png) |

### Verification

Proof the stack actually runs — not just renders.

| Containers | Ollama model |
|---|---|
| ![docker compose ps](docs/verification/docker-ps.png) | ![ollama list](docs/verification/ollama-list.png) |

| Tests | Health check |
|---|---|
| ![pytest](docs/verification/pytest.png) | ![curl health](docs/verification/curl-health.png) |


## Features

- Upload text, Markdown, and PDF documents and ask questions against your own library.
- Grounded answers cite the document and page or chunk used as evidence.
- Hybrid retrieval combines PostgreSQL full-text search and pgvector similarity with reciprocal-rank fusion, then reranks candidates.
- Local Ollama inference is the default; Groq is available as a configured fallback.
- JWT authentication, per-user document isolation, upload limits, and request throttling.
- Stream answers as server-sent events (SSE); inspect retrieval quality with the RAGAS evaluation harness.
- JSON logs and optional Langfuse tracing for operational visibility.

## Architecture

```text
Browser (static HTML/CSS/JS)
  ├── REST: auth, documents, chat, evaluation
  └── SSE: streamed answer and citation events
             │
          FastAPI
       ┌─────┴───────────────┐
       │                     │
 PostgreSQL 16 + pgvector   Redis 7
 users, docs, chunks,       retrieval/answer cache
 conversations, messages
       │
       └── RAG pipeline
           load → chunk → embed → store
           query → hybrid retrieve → rerank → prompt → LLM → cite
                                     │
                       Ollama (primary) / Groq (fallback)
```

## Tech stack

| Area | Technology |
|---|---|
| API | FastAPI, Python 3.11, Pydantic v2 |
| Persistence | PostgreSQL 16, async SQLAlchemy 2.0, pgvector |
| Embeddings / reranking | `BAAI/bge-small-en-v1.5` (384 dimensions), `BAAI/bge-reranker-base` |
| Generation | Ollama (`llama3.1:8b`), optional Groq provider |
| Cache / evaluation / observability | Redis 7, RAGAS, Langfuse |
| UI / delivery | HTML, CSS, vanilla JS, Docker Compose, GitHub Actions |

## Quickstart (Docker Compose)

Prerequisites: Docker Desktop (or Docker Engine with Compose), and enough memory
for the local embedding and language models. The API can start before Ollama has
downloaded its model; model-backed requests require the model to be available.

```bash
cp .env.example .env
# Set APP_SECRET_KEY to a long random value before exposing the service.
docker compose up --build
```

Open [http://localhost:8000](http://localhost:8000). API health is available at
`/health`. To pull the configured Ollama model after startup:

```bash
docker compose exec ollama ollama pull llama3.1:8b
```

Stop with `docker compose down`; add `-v` only if you intend to delete local
database/model data.

## Local development

Requires Python 3.11, PostgreSQL 16 with pgvector, Redis 7, and (for live
generation) Ollama. On Windows, create/activate the virtual environment with
`.venv\Scripts\Activate.ps1`.

```bash
python3.11 -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e "backend[dev]"
copy .env.example .env   # Windows; use cp on macOS/Linux
# Edit .env with your local PostgreSQL/Redis URLs and a random APP_SECRET_KEY.
cd backend
alembic upgrade head
uvicorn app.main:app --reload
```

In another terminal, run tests from the project root:

```bash
pytest
```

Formatting and static checks: `ruff check backend` and `ruff format --check backend`.

## Environment variables

Values below are examples for local development. Keep credentials private and
use a newly generated `APP_SECRET_KEY` for any deployed environment.

| Variable | Purpose |
|---|---|
| `APP_ENV`, `APP_NAME` | Runtime environment and service name |
| `APP_SECRET_KEY` | Signing key for JWTs |
| `JWT_ALGORITHM`, `JWT_EXPIRE_MINUTES` | JWT signing algorithm and token lifetime |
| `DATABASE_URL` | Async PostgreSQL connection URL |
| `REDIS_URL` | Redis connection URL |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | Ollama endpoint and model |
| `GROQ_API_KEY`, `GROQ_MODEL`, `LLM_PROVIDER` | Optional Groq credentials/model and selected provider |
| `EMBEDDING_MODEL`, `RERANKER_MODEL` | Local sentence-transformer model identifiers |
| `TOP_K_RETRIEVE`, `TOP_K_RERANK` | Candidate and final context counts |
| `CHUNK_SIZE`, `CHUNK_OVERLAP` | Ingestion chunking parameters |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | Optional Langfuse tracing configuration |
| `RATE_LIMIT_PER_MINUTE` | Per-user/API request limit |
| `UPLOAD_DIR`, `MAX_UPLOAD_MB` | Upload storage location and size limit |
| `CORS_ORIGINS` | JSON array of allowed browser origins |

See [.env.example](.env.example) for the complete variable list and defaults.

## API reference

Interactive OpenAPI documentation is available at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `POST` | `/auth/register` | Create an account |
| `POST` | `/auth/login` | Obtain a bearer token |
| `POST` | `/documents` | Upload a supported document |
| `GET` | `/documents` | List the current user's documents |
| `DELETE` | `/documents/{document_id}` | Delete an owned document |
| `POST` | `/chat` | Ask a question; stream SSE events |
| `GET` | `/eval/summary` | Read the latest evaluation summary |

Example:

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"reader@example.com","password":"a-long-local-password"}'
curl -X POST http://localhost:8000/documents \
  -H "Authorization: Bearer <token>" \
  -F "file=@sample_docs/sample.txt"
curl -N -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the main idea in my document?"}'
```

SSE output uses `event: token`, `event: citations`, and `event: done` records.
Errors use a JSON `detail` response before streaming begins.

## Evaluation

The `eval/` folder contains a small, editable sample set and the RAGAS runner.
Use a representative, domain-specific dataset for meaningful claims; ten
examples are a smoke-test baseline, not a benchmark.

| Metric | What it measures | Baseline |
|---|---|---|
| Faithfulness | Whether answer claims are supported by retrieved context | Run `python eval/run_ragas.py` |
| Answer relevancy | Whether the answer addresses the question | Run `python eval/run_ragas.py` |
| Context precision | Whether retrieved context is useful and ranked well | Run `python eval/run_ragas.py` |
| Context recall | Whether reference-relevant evidence was retrieved | Run `python eval/run_ragas.py` |

Metrics are intentionally not fabricated in this repository. The RAGAS judge
uses the configured Ollama model by default (or Groq when selected), and should
be run against a representative held-out dataset.

## Project structure

```text
.
├── backend/
│   ├── app/                 # API, persistence, auth, and RAG pipeline
│   ├── migrations/          # Alembic schema history
│   └── tests/               # Unit and API tests
├── eval/                    # Evaluation dataset and RAGAS runner
├── frontend/                # Static browser application
├── sample_docs/             # Safe sample input document
├── .github/                 # CI, issue and PR templates
├── docker-compose.yml
└── README.md
```

## Roadmap

- [ ] Add robust PDF extraction and page-level citation metadata.
- [ ] Publish reproducible RAGAS results over a curated, larger dataset.
- [ ] Add conversation history and document-management UI polish.
- [ ] Add deployment-specific secret and persistence instructions for Render/Railway.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup, style, test, and pull request
guidance. Bug reports and feature requests can use the templates in `.github/`.

## License

MIT; see [LICENSE](LICENSE).
