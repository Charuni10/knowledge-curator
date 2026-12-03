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

Early build. Current milestone: ingestion.

- [x] Project scaffold
- [x] Blog ingestion (`trafilatura`)
- [x] YouTube transcript ingestion
- [x] Local SQLite storage for raw ingested resources
- [ ] LLM summarization + auto-categorization
- [ ] Neo4j topic graph + study-path generation
- [ ] RAG chat over saved resources
- [ ] MCP server (add/search/study-path tools)
- [ ] Simple dashboard (React)
- [ ] Opik evaluation suite + CI

## Usage

```bash
pip install -r requirements.txt

# Add a blog post
python -m knowledge_curator add "https://example.com/some-post"

# Add a YouTube video
python -m knowledge_curator add "https://www.youtube.com/watch?v=VIDEO_ID"

# List what's been saved so far
python -m knowledge_curator list
```

Ingested resources (title, source, raw extracted text) are stored in `knowledge.db`
(SQLite) in the current directory.

## Development

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest
```
