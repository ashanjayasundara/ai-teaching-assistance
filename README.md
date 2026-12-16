# RAG Chatbot

A FastAPI backend and Streamlit frontend with:

- **Document Q&A (RAG)**: retrieves chunks from Qdrant and answers with an LLM (Ollama, AWS Bedrock or Azure OpenAI).
- **Database Q&A**: turns a question into a read-only PostgreSQL query, runs it, and explains the result.
- **Conversation memory**: previous messages of the chat session are part of the prompt, and follow-up questions ("and its price?") are rewritten into standalone questions before retrieval / SQL generation.
- **Accounts**: registration, login (JWT), profile, change password. The first account becomes the administrator.
- **Chat history**: sessions and messages are stored per user.
- **Token monitoring**: every answer's prompt/completion tokens are recorded and reported per session, per day and per month, with optional daily/monthly quotas.
- **Streaming**: answers stream token by token (server-sent events).

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt -r frontend/requirements.txt
copy .env.example .env                                # then edit (see below)
docker compose -f docker/docker-compose.yml up -d     # Qdrant + Redis
$env:PYTHONPATH = "src"
uvicorn chatbot.main:app --reload                     # API  -> http://localhost:8000/docs
streamlit run frontend/app.py                         # UI   -> http://localhost:8501
```

Minimum `.env` additions for accounts and history:

| Setting | Notes |
| --- | --- |
| `APP_DB_*` (or reuse `DB_*`) | PostgreSQL role that can create/write tables. Schema `chatbot_app` and all tables are created automatically on startup (`src/chatbot/db/migrations`). |
| `JWT_SECRET_KEY` | Required unless `APP_ENV=local` (a throw-away key is used locally). |
| `OLLAMA_REASONING=false` | For "thinking" models such as qwen3, which can otherwise spend the whole token budget on hidden reasoning. |

The Streamlit app talks to the API at `CHATBOT_API_URL` (default `http://localhost:8000/api/v1`).

## Streamlit UI

- **Sign in / Create account**
- **Chat**: streaming answers, chat sessions in the sidebar, *Documents* or *Database* mode for a new chat, rename / delete / export a chat, and an **Arrange responses** panel: oldest/newest first, chat bubbles or collapsible Q&A cards, show/hide token + source details, and a text filter.
- **Token usage**: today / this month / all time against your limits; daily, monthly and per-session views.
- **Profile**: account details, edit name/email, change password.
- **Knowledge base** (administrators): sync or re-index the documents folder.

## API (`/api/v1`, Bearer token unless noted)

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/auth/register`, `/auth/login` | Create account / get a token (no auth) |
| GET / PATCH | `/auth/me` | Profile |
| POST | `/auth/change-password` | |
| POST | `/chat` | Answer; body `{question, session_id?, mode: "rag"\|"sql"}` |
| POST | `/chat/stream` | Same, as SSE: `session`, `token`…, `done` (usage, sources), `error`, then `[DONE]` |
| GET / POST | `/sessions` | List / create chat sessions |
| GET | `/sessions/{id}/messages` | Chat history |
| PATCH / DELETE | `/sessions/{id}` | Rename / delete |
| GET | `/usage/summary`, `/usage/daily?days=`, `/usage/monthly?months=`, `/usage/sessions` | Token usage |
| POST / PUT / DELETE | `/knowledge/...` | Manage documents (admin only) |
| GET | `/health` (no prefix, no auth) | Liveness |

> **Breaking change:** chat endpoints now require authentication and no longer take `user_id`; `/chat-marketing` was replaced by `mode: "sql"`.

## Data model (schema `chatbot_app`)

```
users          id, username, email, full_name, password_hash, is_active, is_admin,
               daily_token_limit, monthly_token_limit, created_at, last_login_at
chat_sessions  id, user_id -> users, title, mode (rag|sql), created_at, updated_at
chat_messages  id, session_id -> chat_sessions, role, content, sources (jsonb),
               prompt_tokens, completion_tokens, total_tokens, created_at
token_usage    id, user_id, session_id, message_id, model, prompt_tokens,
               completion_tokens, total_tokens, estimated, usage_date (UTC), created_at
```

`token_usage` is an append-only ledger; daily, monthly and per-session numbers are aggregated from it, and it survives deleting a chat so totals and quotas stay accurate. Token counts come from the model's own usage report; if a model reports none they are estimated (`estimated = true`). Answers served from the Redis cache cost 0 tokens. Limits: a per-user value overrides `DEFAULT_*_TOKEN_LIMIT`; `0` means unlimited.

## Layout

```
src/chatbot/
  main.py, app.py     ASGI entrypoint, create_app() factory
  api/                routers (auth, chat, sessions, usage, knowledge), dependencies, error handlers
  core/               settings, container (composition root), security, cache, exceptions
  db/                 SQL migrations + runner
  repositories/       asyncpg data access (users, chat, usage)
  services/           auth, conversation, RAG chat, SQL chat, usage, token tracking, indexing
  providers/          LLM / embedding / DB pool factories
  schemas/            Pydantic request/response models
frontend/             Streamlit app (app.py, api_client.py, views/)
tests/                pytest suite (no external services required)
```

## Development

```powershell
pytest
ruff check src tests frontend
ruff format src tests frontend
```

## Notes and limitations

- **Keep user data away from SQL chat.** The generated SQL is limited to one `SELECT`/`WITH`, runs in a read-only transaction with a timeout and row cap, and may not reference the `chatbot_app` schema. Still, use a **read-only role** for `DB_*`, and for production put `APP_DB_*` in a separate database.
- If the client disconnects mid-stream, the partial answer and its tokens are not recorded.
- Logins live in Streamlit's session state: refreshing the browser tab signs you out.
- Days and months for usage are in UTC.
- `CHUNK_OVERLAP` must be smaller than `CHUNK_SIZE`. `sync-folder` skips files whose content hash is unchanged.
