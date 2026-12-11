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

## Status

Early build. Current milestone: Opik evaluation suite.

- [x] Project scaffold
- [x] Blog ingestion (`trafilatura`)
- [x] YouTube transcript ingestion
- [x] Local SQLite storage for raw ingested resources
- [x] LLM summarization + auto-categorization (pluggable backend — free/local via Ollama by default, OpenAI supported)
- [x] Manual-paste ingestion path for LinkedIn posts (no public scraping API)
- [x] Topic prerequisite graph + study-path generation (pluggable backend — free/local JSON file by default, Neo4j supported)
- [x] RAG chat over saved resources (chunking + embeddings + cosine retrieval, pluggable backend — free/local via Ollama by default, OpenAI supported)
- [x] MCP server (`add_resource`, `search_knowledge`, `get_study_path` tools for any MCP-compatible assistant)
- [x] Opik evaluation suite (hallucination, categorization accuracy, retrieval relevance, latency — against a real judge LLM, no API key or Opik account needed)
- [x] Web app auth backend ([backend/](backend/) — FastAPI + SQLAlchemy + SQLite, register/login/refresh/logout)
- [x] Web app core domain API (add/list resources, study-path, ask, category-edit — all per-user)
- [ ] CLI/MCP migrated to be thin clients of this one backend (single source of truth)
- [ ] React frontend

## Usage

```bash
pip install -r requirements.txt

# Add a blog post (summarized + categorized automatically via a local LLM)
python -m knowledge_curator add "https://example.com/some-post"

# Add a YouTube video
python -m knowledge_curator add "https://www.youtube.com/watch?v=VIDEO_ID"

# Add a LinkedIn post (or anything else) by pasting its text manually
python -m knowledge_curator add-text "https://www.linkedin.com/posts/..." --title "..." --file post.txt

# Skip LLM enrichment (fast ingestion only, e.g. offline or for CI)
python -m knowledge_curator add "https://example.com/some-post" --skip-llm

# List what's been saved so far, with category and summary
python -m knowledge_curator list

# Show saved resources grouped by topic, in prerequisite-first study order
python -m knowledge_curator study-path

# Ask a question grounded only in what you've saved
python -m knowledge_curator ask "what have I saved about MCP?"
```

Ingested resources (title, source, raw extracted text, summary, key points, category) are
stored in `knowledge.db` (SQLite) in the current directory.

### LLM backend

Summarization/categorization runs through a swappable `LLMClient` interface
(`src/knowledge_curator/llm/`). Default is **Ollama**, running locally for free:

```bash
ollama pull mistral   # one-time
ollama serve          # if not already running
```

To use OpenAI instead:

```bash
pip install openai
export OPENAI_API_KEY=sk-...
export KC_LLM_PROVIDER=openai
```

Adding another provider (Azure OpenAI, Bedrock, ...) means implementing the one-method
`LLMClient` protocol and registering it in `llm/factory.py` — no other code changes.

### Topic graph backend

Study-path generation runs through a swappable `TopicGraphClient` interface
(`src/knowledge_curator/graph/`). Default is a local **JSON file** (`graph.json`) —
no setup, no external service. To use Neo4j instead:

```bash
pip install neo4j
```

Run a local Neo4j instance — either [Neo4j Desktop](https://neo4j.com/download/)
(create a Local DBMS, set a password, start it) or Docker
(`docker run -p 7474:7474 -p 7687:7687 neo4j`) — then copy `.env.example` to `.env`
and fill in your connection details:

```
KC_GRAPH_PROVIDER=neo4j
NEO4J_URI=neo4j://127.0.0.1:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=...
```

`.env` is loaded automatically (and gitignored — never commit it).

### Embedding backend

RAG retrieval runs through a swappable `EmbeddingClient` interface
(`src/knowledge_curator/embeddings/`). Default is **Ollama** (`nomic-embed-text`),
running locally for free:

```bash
ollama pull nomic-embed-text   # one-time
```

Chunks and their embeddings are stored in `knowledge.db` alongside each resource;
retrieval is brute-force cosine similarity (fine at personal-library scale, no vector
DB needed). To use OpenAI embeddings instead, set `KC_EMBEDDING_PROVIDER=openai`
(same `OPENAI_API_KEY` as the LLM backend).

## MCP server

Exposes three tools — `add_resource`, `search_knowledge`, `get_study_path` — so any
MCP-compatible assistant (Claude Desktop, Claude Code) can use this project directly
instead of going through the CLI.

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
