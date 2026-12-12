import knowledge_curator.mcp_server as mcp_server
from knowledge_curator.api_client import ApiError, NotLoggedInError


class FakeApiClient:
    def __init__(self):
        self.add_resource_result = None
        self.ask_result = None
        self.study_path_result = None
        self.raise_error: Exception | None = None

    def add_resource(self, url=None, text=None, title=None):
        if self.raise_error:
            raise self.raise_error
        return self.add_resource_result

    def ask(self, question, resource_id=None, top_k=5):
        if self.raise_error:
            raise self.raise_error
        return self.ask_result

    def get_study_path(self):
        if self.raise_error:
            raise self.raise_error
        return self.study_path_result


def _resource(title="A LinkedIn Post", url="https://www.linkedin.com/posts/example", category="RAG", summary="a short summary"):
    return {
        "id": "res-1",
        "title": title,
        "url": url,
        "category": category,
        "summary": summary,
    }


def test_add_resource_with_manual_content(monkeypatch):
    fake = FakeApiClient()
    fake.add_resource_result = _resource()
    monkeypatch.setattr(mcp_server, "_client", lambda: fake)

    result = mcp_server.add_resource(
        url="https://www.linkedin.com/posts/example",
        content="Some pasted content about RAG systems.",
        title="A LinkedIn Post",
    )

    assert result["title"] == "A LinkedIn Post"
    assert result["category"] == "RAG"
    assert result["summary"] == "a short summary"
    assert "error" not in result


def test_add_resource_surfaces_errors_without_crashing(monkeypatch):
    fake = FakeApiClient()
    fake.raise_error = ApiError(400, "could not fetch content")
    monkeypatch.setattr(mcp_server, "_client", lambda: fake)

    result = mcp_server.add_resource(url="https://example.com/this-domain-should-not-resolve-xyz")

    assert "error" in result


def test_add_resource_surfaces_not_logged_in(monkeypatch):
    fake = FakeApiClient()
    fake.raise_error = NotLoggedInError("not logged in -- run `knowledge_curator login` first")
    monkeypatch.setattr(mcp_server, "_client", lambda: fake)

    result = mcp_server.add_resource(url="https://example.com/x")

    assert "not logged in" in result["error"]


def test_search_knowledge_returns_grounded_answer_with_sources(monkeypatch):
    fake = FakeApiClient()
    fake.ask_result = {
        "text": "MCP lets agents call tools.",
        "sources": [{"title": "MCP Explainer", "url": "https://example.com/mcp"}],
    }
    monkeypatch.setattr(mcp_server, "_client", lambda: fake)

    result = mcp_server.search_knowledge(question="what is MCP?")

    assert result["answer"] == "MCP lets agents call tools."
    assert result["sources"] == [{"title": "MCP Explainer", "url": "https://example.com/mcp"}]


def test_search_knowledge_with_nothing_saved(monkeypatch):
    fake = FakeApiClient()
    fake.ask_result = {"text": "Nothing saved yet to answer from.", "sources": []}
    monkeypatch.setattr(mcp_server, "_client", lambda: fake)

    result = mcp_server.search_knowledge(question="anything")

    assert result["sources"] == []


def test_get_study_path_groups_resources_by_topic_in_order(monkeypatch):
    fake = FakeApiClient()
    fake.study_path_result = [
        {"topic": "Vector Databases & Embeddings", "resources": [{"title": "Embeddings Primer", "url": "https://example.com/embeddings"}]},
        {"topic": "RAG", "resources": [{"title": "RAG Guide", "url": "https://example.com/rag"}]},
        {"topic": "Prompt Engineering", "resources": []},
    ]
    monkeypatch.setattr(mcp_server, "_client", lambda: fake)

    result = mcp_server.get_study_path()

    topics = [entry["topic"] for entry in result["study_path"]]
    assert topics.index("Vector Databases & Embeddings") < topics.index("RAG")
    assert "Prompt Engineering" not in topics  # empty topics filtered out
    rag_entry = next(e for e in result["study_path"] if e["topic"] == "RAG")
    assert rag_entry["resources"] == [{"title": "RAG Guide", "url": "https://example.com/rag"}]


def test_get_study_path_with_nothing_categorized(monkeypatch):
    fake = FakeApiClient()
    fake.study_path_result = []
    monkeypatch.setattr(mcp_server, "_client", lambda: fake)

    result = mcp_server.get_study_path()

    assert result["study_path"] == []
    assert "message" in result


def test_get_study_path_surfaces_errors(monkeypatch):
    fake = FakeApiClient()
    fake.raise_error = ApiError(0, "could not reach backend")
    monkeypatch.setattr(mcp_server, "_client", lambda: fake)

    result = mcp_server.get_study_path()

    assert "error" in result
