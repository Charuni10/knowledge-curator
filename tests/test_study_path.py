from knowledge_curator.graph.memory_client import MemoryGraphClient
from knowledge_curator.study_path import generate_study_path, place_new_topic, seed_taxonomy


class FakeLLMClient:
    def __init__(self, response: str):
        self.response = response
        self.last_prompt: str | None = None

    def complete(self, prompt: str, system: str | None = None) -> str:
        self.last_prompt = prompt
        return self.response


def test_seed_taxonomy_orders_prerequisites_before_dependents(tmp_path):
    client = MemoryGraphClient(tmp_path / "graph.json")
    seed_taxonomy(client)

    order = generate_study_path(client)

    assert order.index("Vector Databases & Embeddings") < order.index("RAG")
    assert order.index("Prompt Engineering") < order.index("AI Agents")
    assert order.index("AI Agents") < order.index("MCP (Model Context Protocol)")


def test_place_new_topic_adds_prerequisite_edges(tmp_path):
    client = MemoryGraphClient(tmp_path / "graph.json")
    seed_taxonomy(client)

    llm = FakeLLMClient('["RAG", "AI Agents"]')
    place_new_topic("Agentic RAG", client, llm)

    assert client.prerequisites_of("Agentic RAG") == ["AI Agents", "RAG"]

    order = generate_study_path(client)
    assert order.index("RAG") < order.index("Agentic RAG")
    assert order.index("AI Agents") < order.index("Agentic RAG")


def test_place_new_topic_ignores_hallucinated_topics_not_in_graph(tmp_path):
    client = MemoryGraphClient(tmp_path / "graph.json")
    seed_taxonomy(client)

    # LLM invents a prerequisite that doesn't actually exist in the graph.
    llm = FakeLLMClient('["Quantum Computing"]')
    place_new_topic("Agentic RAG", client, llm)

    assert client.prerequisites_of("Agentic RAG") == []


def test_place_new_topic_with_no_existing_topics_skips_llm_call(tmp_path):
    client = MemoryGraphClient(tmp_path / "graph.json")
    llm = FakeLLMClient("should not be called")

    place_new_topic("Solo Topic", client, llm)

    assert client.topics() == ["Solo Topic"]
    assert llm.last_prompt is None


def test_generate_study_path_handles_empty_graph(tmp_path):
    client = MemoryGraphClient(tmp_path / "graph.json")

    assert generate_study_path(client) == []
