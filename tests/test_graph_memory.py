from knowledge_curator.graph.memory_client import MemoryGraphClient


def test_add_topic_and_prerequisite(tmp_path):
    client = MemoryGraphClient(tmp_path / "graph.json")

    client.add_topic("RAG")
    client.add_topic("Vector Databases & Embeddings")
    client.add_prerequisite("RAG", "Vector Databases & Embeddings")

    assert client.topics() == ["RAG", "Vector Databases & Embeddings"]
    assert client.prerequisites_of("RAG") == ["Vector Databases & Embeddings"]
    assert client.prerequisites_of("Vector Databases & Embeddings") == []


def test_add_prerequisite_refuses_self_loop(tmp_path):
    client = MemoryGraphClient(tmp_path / "graph.json")

    client.add_prerequisite("RAG", "RAG")

    assert client.prerequisites_of("RAG") == []


def test_add_prerequisite_refuses_cycle(tmp_path):
    client = MemoryGraphClient(tmp_path / "graph.json")

    client.add_prerequisite("A", "B")
    client.add_prerequisite("B", "A")  # would create a cycle; must be refused

    assert client.prerequisites_of("A") == ["B"]
    assert client.prerequisites_of("B") == []


def test_persists_across_reload(tmp_path):
    path = tmp_path / "graph.json"
    client = MemoryGraphClient(path)
    client.add_prerequisite("RAG", "Vector Databases & Embeddings")

    reloaded = MemoryGraphClient(path)

    assert reloaded.prerequisites_of("RAG") == ["Vector Databases & Embeddings"]
