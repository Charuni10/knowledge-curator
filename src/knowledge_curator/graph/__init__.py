"""Pluggable topic-graph backends for study-path ordering."""

from knowledge_curator.graph.base import TopicGraphClient
from knowledge_curator.graph.factory import get_graph_client

__all__ = ["TopicGraphClient", "get_graph_client"]
