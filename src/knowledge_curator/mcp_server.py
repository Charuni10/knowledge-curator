"""MCP server exposing Knowledge Curator as tools for any MCP-compatible assistant.

A thin client over the backend/ FastAPI app, same as the CLI -- run
`python -m knowledge_curator login` once first (it caches a token both this and the
CLI read from ~/.knowledge_curator/credentials.json), then point an MCP client
(Claude Desktop, Claude Code) at this command.

Run with: python -m knowledge_curator.mcp_server
"""

from __future__ import annotations

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

from knowledge_curator.api_client import ApiClient, ApiError, NotLoggedInError

load_dotenv()

mcp = MCPServer("knowledge-curator")


def _client() -> ApiClient:
    return ApiClient()


@mcp.tool()
def add_resource(url: str, content: str | None = None, title: str | None = None) -> dict:
    """Save a resource to the knowledge base: summarizes, categorizes, and embeds it
    for later search and study-path placement.

    Args:
        url: The resource's URL. Used as a unique key, and fetched live for blog
            articles and YouTube videos. For sources with no public API (e.g. a
            LinkedIn post), pass a reference URL here and the text via `content`.
        content: Manually-pasted content, for sources that can't be fetched live.
            When provided, `url` is not fetched and is stored for reference only.
        title: Optional title, used only when `content` is provided manually.
    """
    try:
        if content:
            resource = _client().add_resource(text=content, title=title)
        else:
            resource = _client().add_resource(url=url)
        return {
            "id": resource["id"],
            "title": resource["title"],
            "url": resource["url"],
            "category": resource["category"],
            "summary": resource["summary"],
        }
    except (ApiError, NotLoggedInError) as exc:
        return {"error": str(exc)}


@mcp.tool()
def search_knowledge(question: str, top_k: int = 5) -> dict:
    """Answer a question using only content saved to the knowledge base, with sources.

    Args:
        question: The question to answer.
        top_k: How many of the most relevant saved chunks to use as context.
    """
    try:
        answer = _client().ask(question, top_k=top_k)
        return {
            "answer": answer["text"],
            "sources": [{"title": s["title"] or s["url"], "url": s["url"]} for s in answer["sources"]],
        }
    except (ApiError, NotLoggedInError) as exc:
        return {"error": str(exc)}


@mcp.tool()
def get_study_path() -> dict:
    """Return saved resources grouped by topic, in prerequisite-first study order
    (e.g. "Vector Databases & Embeddings" is recommended before "RAG").
    """
    try:
        topics = _client().get_study_path()
    except (ApiError, NotLoggedInError) as exc:
        return {"error": str(exc)}

    study_path = [
        {
            "topic": topic["topic"],
            "resources": [
                {"title": r["title"] or r["url"], "url": r["url"]} for r in topic["resources"]
            ],
        }
        for topic in topics
        if topic["resources"]
    ]

    if not study_path:
        return {"study_path": [], "message": "no categorized resources yet"}
    return {"study_path": study_path}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
