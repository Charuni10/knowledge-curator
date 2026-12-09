"""MCP server exposing Knowledge Curator as tools for any MCP-compatible assistant.

Run with: python -m knowledge_curator.mcp_server
Or point an MCP client (Claude Desktop, Claude Code) at this command directly.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

from knowledge_curator.embeddings import get_embedding_client
from knowledge_curator.enrich import enrich_resource
from knowledge_curator.graph import get_graph_client
from knowledge_curator.ingest import classify_url, extract_blog, extract_youtube
from knowledge_curator.llm import get_client
from knowledge_curator.models import ResourceStore
from knowledge_curator.rag import answer_question, embed_resource
from knowledge_curator.study_path import generate_study_path, place_new_topic, seed_taxonomy

load_dotenv()

DB_PATH = os.environ.get("KC_DB_PATH", "knowledge.db")

mcp = MCPServer("knowledge-curator")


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
    store = ResourceStore(DB_PATH)
    try:
        if content:
            resource = store.add(url, "linkedin", title, content)
        else:
            source_type = classify_url(url)
            if source_type == "youtube":
                extracted = extract_youtube(url)
                resource = store.add(url, source_type, None, extracted.text)
            else:
                extracted = extract_blog(url)
                resource = store.add(url, source_type, extracted.title, extracted.text)

        result: dict = {
            "id": resource.id,
            "title": resource.title,
            "url": resource.url,
            "chars_extracted": len(resource.content),
        }

        try:
            enrichment = enrich_resource(resource.content, get_client())
            store.set_enrichment(
                resource.id,
                enrichment.summary,
                enrichment.key_points,
                enrichment.category,
                enrichment.is_new_category,
            )
            result["category"] = enrichment.category
            result["summary"] = enrichment.summary
        except Exception as exc:
            # Broad on purpose: an unreachable LLM backend can raise its own
            # exception types (e.g. requests.Timeout), not just our RuntimeError.
            result["enrichment_warning"] = str(exc)

        try:
            result["chunks_embedded"] = embed_resource(resource, get_embedding_client(), store)
        except Exception as exc:
            result["embedding_warning"] = str(exc)

        return result
    except ValueError as exc:
        return {"error": str(exc)}
    finally:
        store.close()


@mcp.tool()
def search_knowledge(question: str, top_k: int = 5) -> dict:
    """Answer a question using only content saved to the knowledge base, with sources.

    Args:
        question: The question to answer.
        top_k: How many of the most relevant saved chunks to use as context.
    """
    store = ResourceStore(DB_PATH)
    try:
        answer = answer_question(question, store, get_embedding_client(), get_client(), top_k=top_k)
        return {
            "answer": answer.text,
            "sources": [{"title": r.title or r.url, "url": r.url} for r in answer.sources],
        }
    except Exception as exc:
        return {"error": str(exc)}
    finally:
        store.close()


@mcp.tool()
def get_study_path() -> dict:
    """Return saved resources grouped by topic, in prerequisite-first study order
    (e.g. "Vector Databases & Embeddings" is recommended before "RAG").
    """
    store = ResourceStore(DB_PATH)
    try:
        resources = store.list()
    finally:
        store.close()

    categories = sorted({r.category for r in resources if r.category})
    if not categories:
        return {"study_path": [], "message": "no categorized resources yet"}

    try:
        graph_client = get_graph_client()
        seed_taxonomy(graph_client)

        existing_topics = set(graph_client.topics())
        new_categories = [c for c in categories if c not in existing_topics]
        if new_categories:
            llm_client = get_client()
            for category in new_categories:
                place_new_topic(category, graph_client, llm_client)

        order = generate_study_path(graph_client)
    except Exception as exc:
        # Broad on purpose: the graph backend (e.g. the neo4j driver) raises its
        # own exception hierarchy, not RuntimeError, when it can't connect. Any
        # failure here should surface as a clean tool error, not crash the call.
        return {"error": f"study path unavailable: {exc}"}

    by_category: dict[str, list] = {}
    for resource in resources:
        if resource.category:
            by_category.setdefault(resource.category, []).append(resource)

    study_path = []
    for topic in order:
        items = by_category.get(topic)
        if not items:
            continue
        study_path.append(
            {
                "topic": topic,
                "resources": [{"title": r.title or r.url, "url": r.url} for r in items],
            }
        )

    return {"study_path": study_path}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
