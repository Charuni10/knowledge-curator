import json

import pytest

from knowledge_curator.enrich import enrich_resource


class FakeLLMClient:
    """Deterministic stand-in for a real LLM backend, used so tests don't need Ollama running."""

    def __init__(self, response: str):
        self.response = response
        self.last_prompt: str | None = None
        self.last_system: str | None = None

    def complete(self, prompt: str, system: str | None = None) -> str:
        self.last_prompt = prompt
        self.last_system = system
        return self.response


def _response(**overrides) -> str:
    payload = {
        "summary": "A short summary.",
        "key_points": ["point one", "point two"],
        "category": "RAG",
        "is_new_category": False,
    }
    payload.update(overrides)
    return json.dumps(payload)


def test_enrich_resource_parses_clean_json():
    client = FakeLLMClient(_response())

    enrichment = enrich_resource("some article content", client)

    assert enrichment.summary == "A short summary."
    assert enrichment.key_points == ["point one", "point two"]
    assert enrichment.category == "RAG"
    assert enrichment.is_new_category is False


def test_enrich_resource_tolerates_surrounding_prose():
    # Local models often wrap JSON in commentary despite instructions not to.
    wrapped = f"Sure, here is the JSON:\n{_response(category='Agent Observability', is_new_category=True)}\nHope that helps!"
    client = FakeLLMClient(wrapped)

    enrichment = enrich_resource("content", client)

    assert enrichment.category == "Agent Observability"
    assert enrichment.is_new_category is True


def test_enrich_resource_raises_on_non_json_response():
    client = FakeLLMClient("I cannot help with that.")

    with pytest.raises(ValueError):
        enrich_resource("content", client)


def test_enrich_resource_truncates_long_content():
    client = FakeLLMClient(_response())

    enrich_resource("x" * 20000, client, max_chars=100)

    assert "x" * 101 not in client.last_prompt
    assert "x" * 100 in client.last_prompt
