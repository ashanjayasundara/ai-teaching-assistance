# RAG Chatbot

FastAPI service with two chat modes:

- **Document Q&A (RAG)**: retrieves chunks from Qdrant and answers with an LLM (Ollama, AWS Bedrock or Azure OpenAI). Answers are cached in Redis.
- **SQL chat**: turns a question into a read-only PostgreSQL query, runs it, and explains the result.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env        # then edit
docker compose -f docker/docker-compose.yml up -d   # Qdrant + Redis
$env:PYTHONPATH = "src"
uvicorn chatbot.main:app --reload
```

Interactive docs: <http://localhost:8000/docs>

## Endpoints (`/api/v1`)

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/chat` | RAG answer |
| POST | `/chat/stream` | RAG answer as server-sent events (`token` events, then `[DONE]`) |
| POST | `/chat-marketing` | SQL chat (503 if no database is configured) |
| POST | `/knowledge/ingest-folder`, `/knowledge/ingest-file`, `/knowledge/sync-folder` | Index documents under `DOCUMENTS_ROOT` |
| PUT / DELETE | `/knowledge/documents` | Re-index / remove a document |
| GET | `/health` (no prefix) | Liveness |

## Layout

```
src/chatbot/
  main.py            ASGI entrypoint (uvicorn chatbot.main:app)
  app.py             create_app() factory, lifespan
  api/               routers, dependencies, error handlers
  core/              settings, container (composition root), cache, exceptions, logging
  providers/         LLM / embedding / DB pool factories
  services/          RAG chat, SQL chat, document indexing, SQL guard, prompts
  schemas/           Pydantic request/response models
tests/               pytest suite (no external services required)
```

## Development

```powershell
pytest
ruff check src tests
ruff format src tests
```

## Notes

- Use a **read-only database role** for SQL chat. Generated SQL is also restricted to a single `SELECT`/`WITH` statement, executed in a read-only transaction with a timeout and row cap.
- `CHUNK_OVERLAP` must be smaller than `CHUNK_SIZE`.
- `sync-folder` skips files whose content hash is unchanged. Re-run `PUT /knowledge/documents` (or change the file) after changing chunk settings.
