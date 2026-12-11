# Knowledge Curator — backend (web app)

A separate multi-user FastAPI app, distinct from the root project's single-user CLI/MCP
server. The CLI keeps using its own plain-sqlite3 store (`knowledge.db`) — this is the new
web app backing the React frontend, with real accounts and per-user data.

Auth (register/login/refresh/logout, JWT, password hashing, token blacklist) is adapted from
an existing project ([ApplyVerse](../../applyVerse)) rather than built from scratch, since
that auth system was already solid. Ported here: FastAPI + SQLAlchemy (async) + SQLite by
default instead of Postgres — zero setup, no server process to run locally. SQLAlchemy
makes swapping to Postgres for production a one-line `DATABASE_URL` change
(`postgresql+asyncpg://...`) plus installing `asyncpg`.

## Status

- [x] Auth: register, login, refresh, logout (with token blacklist), protected `/me`
- [x] Data model: `Resource` and `Chunk` tables, both `user_id`-scoped
- [x] Core domain API: add/list resources, study-path, ask (global + per-resource), category-edit
  — all per-user, reusing the root project's ingestion/enrichment/RAG/study-path logic
- [ ] CLI and MCP server migrated to be thin HTTP clients of this backend (single source of
  truth for all three surfaces) — next
- [ ] Categorization feedback loop (manual corrections feed back into the enrichment prompt)

## Setup

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
cp .env.example .env   # and set a real secret_key
```

## Run

```bash
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

Docs at `http://127.0.0.1:8000/docs`.

## Test

```bash
.venv/Scripts/python -m pytest -q
```

Tests spin up a fresh temp-file SQLite DB per test via a `get_db` dependency override —
no shared state, no need for a server running.

## Endpoints (so far)

| Method | Path                           | Auth required | Notes                          |
|--------|---------------------------------|---------------|---------------------------------|
| POST   | `/api/v1/auth/register`         | no          | create account                  |
| POST   | `/api/v1/auth/login`            | no          | returns access + refresh tokens |
| POST   | `/api/v1/auth/refresh`          | no (refresh token in body) | issues new access token |
| POST   | `/api/v1/auth/logout`           | yes         | blacklists the access token     |
| GET    | `/api/v1/auth/me`               | yes         | current user                    |
| POST   | `/api/v1/resources`             | yes         | add a resource (`url` auto-classified blog/YouTube, or `text`+`title` for manual paste) |
| GET    | `/api/v1/resources`             | yes         | list the current user's resources |
| PATCH  | `/api/v1/resources/{id}`        | yes         | edit a resource's category      |
| GET    | `/api/v1/resources/study-path`  | yes         | topics in prerequisite order, with resources grouped under each |
| POST   | `/api/v1/resources/ask`         | yes         | RAG chat; optional `resource_id` to scope to one saved resource |

Each user gets their own topic graph (`backend_data/graphs/{user_id}.json`, memory/JSON
backend only for now — Neo4j multi-tenancy would need a `user_id` property on every node,
left for later if needed).
