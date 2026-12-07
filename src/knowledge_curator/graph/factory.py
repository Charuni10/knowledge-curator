"""Picks a TopicGraphClient backend from KC_GRAPH_PROVIDER. Default: free, local JSON file."""

from __future__ import annotations

import os

from knowledge_curator.graph.base import TopicGraphClient


def get_graph_client(provider: str | None = None) -> TopicGraphClient:
    provider = (provider or os.environ.get("KC_GRAPH_PROVIDER") or "memory").lower()

    if provider == "memory":
        from knowledge_curator.graph.memory_client import MemoryGraphClient

        return MemoryGraphClient(os.environ.get("KC_GRAPH_PATH", "graph.json"))

    if provider == "neo4j":
        from knowledge_curator.graph.neo4j_client import Neo4jGraphClient

        return Neo4jGraphClient()

    raise ValueError(f"unknown KC_GRAPH_PROVIDER {provider!r} (expected 'memory' or 'neo4j')")
