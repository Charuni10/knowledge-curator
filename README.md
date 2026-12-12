# Knowledge Curator

A personal knowledge-aggregation agent: save links from blogs, YouTube, and LinkedIn,
get them summarized and auto-categorized, and have an agent arrange them into a
prerequisite-ordered study path — then ask questions over everything you've saved.

## Why

Links pile up in browser tabs, Notion dumps, and LinkedIn saves, with no real structure
and no sense of what to read/watch first. Knowledge Curator turns a pile of links into
an organized, queryable study plan.

## Planned architecture

- **Ingestion** — `trafilatura` for blog/article text, `youtube-transcript-api` for video
  transcripts, manual paste for LinkedIn (no public scraping API).
- **Summarization & tagging** — LLM-based summary + topic tags per resource.
- **Study graph** — topics stored as a prerequisite graph (Neo4j); new resources are
  placed into the graph and a topological sort produces a recommended study order.
- **Retrieval** — RAG chat over everything you've saved ("what do I have on MCP?").
- **MCP server** — exposes `add_resource`, `search_knowledge`, `get_study_path` as MCP
  tools so the assistant of your choice can use this directly.
- **Evaluation** — an Opik eval suite scoring summarization faithfulness, categorization
  accuracy, and retrieval relevance, wired into CI.

## Architecture

[backend/](backend/) is a FastAPI app and the single source of truth — per-user accounts,
resources, chunks, and topic graphs, all in one SQLite database. The **CLI** and the
**MCP server** are both thin HTTP clients of that one backend (login once, a cached token
is reused by both); a **React frontend** is the third client, still to come. Nothing
touches sqlite3 directly except the backend itself.

- **Ingestion** — `trafilatura` for blog/article text, `youtube-transcript-api` for video
  transcripts, manual paste for LinkedIn (no public scraping API).
- **Summarization & tagging** — LLM-based summary + topic tags per resource.
- **Study graph** — topics stored as a prerequisite graph (per-user, JSON file by default);
  new resources are placed into the graph and a topological sort produces a recommended
  study order.
- **Retrieval** — RAG chat over everything you've saved ("what do I have on MCP?"), global
  or scoped to one saved resource.
- **MCP server** — exposes `add_resource`, `search_knowledge`, `get_study_path` as MCP
  tools so the assistant of your choice can use this directly.
- **Evaluation** — an Opik eval suite scoring summarization faithfulness, categorization
  accuracy, and retrieval relevance, wired into CI.

## Status

- [x] Project scaffold
- [x] Blog ingestion (`trafilatura`)
- [x] YouTube transcript ingestion
- [x] LLM summarization + auto-categorization (pluggable backend — free/local via Ollama by default, OpenAI supported)
- [x] Manual-paste ingestion path for LinkedIn posts (no public scraping API)
- [x] Topic prerequisite graph + study-path generation (pluggable backend — free/local JSON file by default, Neo4j supported)
- [x] RAG chat over saved resources (chunking + embeddings + cosine retrieval, pluggable backend — free/local via Ollama by default, OpenAI supported)
- [x] MCP server (`add_resource`, `search_knowledge`, `get_study_path` tools for any MCP-compatible assistant)
- [x] Opik evaluation suite (hallucination, categorization accuracy, retrieval relevance, latency — against a real judge LLM, no API key or Opik account needed)
- [x] Web app backend ([backend/](backend/) — FastAPI + SQLAlchemy + SQLite, auth + core domain API, per-user)
- [x] CLI and MCP server migrated to be thin HTTP clients of that one backend
- [ ] React frontend
- [ ] Categorization feedback loop (manual corrections feed back into the enrichment prompt)

## Usage

The CLI/MCP server need the backend running — see [backend/README.md](backend/README.md)
to start it (`uvicorn app.main:app`, default `http://127.0.0.1:8000`).

```bash
pip install -r requirements.txt

# One-time: create an account directly against the backend, e.g.
curl -X POST http://127.0.0.1:8000/api/v1/auth/register -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"...","first_name":"...","last_name":"..."}'

# Log in -- caches a token at ~/.knowledge_curator/credentials.json, reused by the CLI and MCP server
python -m knowledge_curator login --email you@example.com --password ...

# Add a blog post (summarized + categorized automatically via a local LLM)
python -m knowledge_curator add "https://example.com/some-post"

# Add a YouTube video
python -m knowledge_curator add "https://www.youtube.com/watch?v=VIDEO_ID"

# Add a LinkedIn post (or anything else) by pasting its text manually
python -m knowledge_curator add-text --title "..." --file post.txt

# List what's been saved so far, with category and summary
python -m knowledge_curator list

# Show saved resources grouped by topic, in prerequisite-first study order
python -m knowledge_curator study-path

# Ask a question grounded only in what you've saved (optionally --resource-id to scope to one)
python -m knowledge_curator ask "what have I saved about MCP?"
```

`--api-url` (or `KC_API_URL`) points the CLI at a non-default backend.

### LLM / embedding / topic graph backends

These are all configured on the **backend**, not the CLI — see
[backend/README.md](backend/README.md) and the root project's `.env.example` for the
pluggable `LLMClient` / `EmbeddingClient` / `TopicGraphClient` interfaces (Ollama/OpenAI,
JSON-file/Neo4j). The CLI and MCP server don't know or care which backend is in use.

## MCP server

Exposes three tools — `add_resource`, `search_knowledge`, `get_study_path` — so any
MCP-compatible assistant (Claude Desktop, Claude Code) can use this project directly
instead of going through the CLI. Same login as the CLI (`python -m knowledge_curator
login`) — both read the same cached token.

Run it directly to check it starts:

```bash
python -m knowledge_curator.mcp_server
```

To wire it into Claude Desktop, add to its MCP config (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "knowledge-curator": {
      "command": "E:\\knowledge-curator\\.venv\\Scripts\\python.exe",
      "args": ["-m", "knowledge_curator.mcp_server"],
      "cwd": "E:\\knowledge-curator"
    }
  }
}
```

(Adjust the Python path to wherever your virtualenv lives.) All tools gracefully
return a JSON `error` field rather than crashing if a backend — Ollama, Neo4j — is
unreachable, so a flaky local service degrades the response instead of the whole call.

## Evaluation suite

Scores this project's own pipeline — not a toy example — on the same dimensions as
a production Opik eval suite: summarization faithfulness (Hallucination), categorization
accuracy (exact match against a small golden set), retrieval relevance (AnswerRelevance),
and latency. Runs entirely locally via Ollama as the judge LLM — no API key, no Opik
account needed (`track=False`).

```bash
python -m knowledge_curator eval
```

The harness logic itself (case iteration, pass/fail thresholds, latency timing) is unit
tested with fake scorers and runs in CI on every push; the live run against a real judge
LLM is a local-only step since CI has no Ollama instance to call.

## Development

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest
```
