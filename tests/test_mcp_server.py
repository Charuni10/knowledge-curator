import json

import knowledge_curator.mcp_server as mcp_server
from knowledge_curator.graph.memory_client import MemoryGraphClient
from knowledge_curator.models import ResourceStore


class FakeLLMClient:
    def __init__(self, response: str):
        self.response = response

    def complete(self, prompt: str, system: str | None = None) -> str:
        return self.response


class FakeEmbeddingClient:
    def embed(self, text: str) -> list[float]:
        return [float(len(text) % 7), 1.0]


def _enrichment_response(category="RAG", is_new_category=False) -> str:
    return json.dumps(
        {
            "summary": "a short summary",
            "key_points": ["point one", "point two"],
            "category": category,
            "is_new_category": is_new_category,
        }
    )


def test_add_resource_with_manual_content(tmp_path, monkeypatch):
    mcp_server.DB_PATH = str(tmp_path / "test.db")
    monkeypatch.setattr(mcp_server, "get_client", lambda: FakeLLMClient(_enrichment_response()))
    monkeypatch.setattr(mcp_server, "get_embedding_client", lambda: FakeEmbeddingClient())

    result = mcp_server.add_resource(
        url="https://www.linkedin.com/posts/example",
        content="Some pasted content about RAG systems.",
        title="A LinkedIn Post",
    )

    assert result["title"] == "A LinkedIn Post"
    assert result["category"] == "RAG"
    assert result["summary"] == "a short summary"
    assert result["chunks_embedded"] == 1
    assert "error" not in result
    assert "enrichment_warning" not in result


def test_add_resource_surfaces_fetch_errors_without_crashing(tmp_path, monkeypatch):
    mcp_server.DB_PATH = str(tmp_path / "test.db")

    result = mcp_server.add_resource(url="https://example.com/this-domain-should-not-resolve-xyz")

    assert "error" in result


def test_search_knowledge_returns_grounded_answer_with_sources(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    mcp_server.DB_PATH = str(db_path)

    store = ResourceStore(db_path)
    resource = store.add("https://example.com/mcp", "blog", "MCP Explainer", "MCP tools for agents")
    from knowledge_curator.rag import embed_resource

    embed_resource(resource, FakeEmbeddingClient(), store)
    store.close()

    monkeypatch.setattr(mcp_server, "get_client", lambda: FakeLLMClient("MCP lets agents call tools."))
    monkeypatch.setattr(mcp_server, "get_embedding_client", lambda: FakeEmbeddingClient())

    result = mcp_server.search_knowledge(question="what is MCP?")

    assert result["answer"] == "MCP lets agents call tools."
    assert result["sources"] == [{"title": "MCP Explainer", "url": "https://example.com/mcp"}]


def test_search_knowledge_with_nothing_saved(tmp_path, monkeypatch):
    mcp_server.DB_PATH = str(tmp_path / "test.db")
    monkeypatch.setattr(mcp_server, "get_client", lambda: FakeLLMClient("should not be called"))
    monkeypatch.setattr(mcp_server, "get_embedding_client", lambda: FakeEmbeddingClient())

    result = mcp_server.search_knowledge(question="anything")

    assert result["sources"] == []


def test_get_study_path_groups_resources_by_topic_in_order(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    mcp_server.DB_PATH = str(db_path)

    store = ResourceStore(db_path)
    rag_resource = store.add("https://example.com/rag", "blog", "RAG Guide", "content")
    store.set_enrichment(rag_resource.id, "summary", [], "RAG", False)
    embed_resource_doc = store.add("https://example.com/embeddings", "blog", "Embeddings Primer", "content")
    store.set_enrichment(embed_resource_doc.id, "summary", [], "Vector Databases & Embeddings", False)
    store.close()

    graph_client = MemoryGraphClient(tmp_path / "graph.json")
    monkeypatch.setattr(mcp_server, "get_graph_client", lambda: graph_client)

    result = mcp_server.get_study_path()

    topics = [entry["topic"] for entry in result["study_path"]]
    assert topics.index("Vector Databases & Embeddings") < topics.index("RAG")
    rag_entry = next(e for e in result["study_path"] if e["topic"] == "RAG")
    assert rag_entry["resources"] == [{"title": "RAG Guide", "url": "https://example.com/rag"}]


def test_get_study_path_with_nothing_categorized(tmp_path):
    mcp_server.DB_PATH = str(tmp_path / "test.db")

    result = mcp_server.get_study_path()

    assert result["study_path"] == []
    assert "message" in result
