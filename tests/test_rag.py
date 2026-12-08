from knowledge_curator.models import ResourceStore
from knowledge_curator.rag import answer_question, chunk_text, embed_resource, retrieve


class FakeEmbeddingClient:
    """Deterministic stand-in: embeds text as a bag-of-words count vector over a
    fixed vocabulary, so similarity is meaningful without needing Ollama running."""

    VOCAB = ["rag", "embeddings", "agents", "mcp", "unrelated"]

    def embed(self, text: str) -> list[float]:
        lowered = text.lower()
        return [float(lowered.count(word)) for word in self.VOCAB]


class FakeLLMClient:
    def __init__(self, response: str = "a grounded answer"):
        self.response = response
        self.last_prompt: str | None = None

    def complete(self, prompt: str, system: str | None = None) -> str:
        self.last_prompt = prompt
        return self.response


def test_chunk_text_splits_long_text_with_overlap():
    text = "x" * 2000

    chunks = chunk_text(text, chunk_size=800, overlap=100)

    assert len(chunks) == 3
    # the overlap means the tail of chunk N reappears at the head of chunk N+1
    assert chunks[0][-100:] == chunks[1][:100]


def test_chunk_text_returns_single_chunk_for_short_text():
    assert chunk_text("short text", chunk_size=800) == ["short text"]


def test_chunk_text_returns_empty_for_blank_text():
    assert chunk_text("   ") == []


def test_embed_resource_stores_one_chunk_per_piece(tmp_path):
    store = ResourceStore(tmp_path / "test.db")
    resource = store.add("https://example.com/a", "blog", "Title", "x" * 2000)

    count = embed_resource(resource, FakeEmbeddingClient(), store)

    assert count == 3
    assert len(store.all_chunks()) == 3
    store.close()


def test_retrieve_ranks_relevant_chunk_first(tmp_path):
    store = ResourceStore(tmp_path / "test.db")
    rag_resource = store.add("https://example.com/rag", "blog", "RAG Guide", "RAG and embeddings explained")
    unrelated_resource = store.add(
        "https://example.com/other", "blog", "Unrelated", "totally unrelated content here"
    )
    embed_resource(rag_resource, FakeEmbeddingClient(), store)
    embed_resource(unrelated_resource, FakeEmbeddingClient(), store)

    results = retrieve("tell me about RAG and embeddings", store, FakeEmbeddingClient(), top_k=2)

    assert results[0].resource_id == rag_resource.id
    assert results[0].score > results[1].score
    store.close()


def test_retrieve_returns_empty_when_nothing_embedded(tmp_path):
    store = ResourceStore(tmp_path / "test.db")

    assert retrieve("anything", store, FakeEmbeddingClient()) == []
    store.close()


def test_answer_question_grounds_prompt_in_retrieved_context(tmp_path):
    store = ResourceStore(tmp_path / "test.db")
    resource = store.add("https://example.com/mcp", "blog", "MCP Explainer", "MCP tools for agents")
    embed_resource(resource, FakeEmbeddingClient(), store)

    llm = FakeLLMClient("MCP lets agents call tools.")
    answer = answer_question("what is MCP?", store, FakeEmbeddingClient(), llm)

    assert answer.text == "MCP lets agents call tools."
    assert "MCP Explainer" in llm.last_prompt
    assert len(answer.sources) == 1
    assert answer.sources[0].id == resource.id
    store.close()


def test_answer_question_with_nothing_saved_skips_llm_call(tmp_path):
    store = ResourceStore(tmp_path / "test.db")
    llm = FakeLLMClient("should not be called")

    answer = answer_question("anything", store, FakeEmbeddingClient(), llm)

    assert answer.sources == []
    assert llm.last_prompt is None
    store.close()
