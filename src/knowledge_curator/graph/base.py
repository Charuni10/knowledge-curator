"""Provider-agnostic topic-graph interface.

A topic "requires" (depends on) zero or more prerequisite topics. Both
backends (in-memory/JSON, Neo4j) implement this same protocol, so study-path
generation never depends on which one is active.
"""

from __future__ import annotations

from typing import Protocol


class TopicGraphClient(Protocol):
    def add_topic(self, name: str) -> None:
        """Ensure a topic node exists, with no prerequisites by default."""
        ...

    def add_prerequisite(self, topic: str, prerequisite: str) -> None:
        """Record that `topic` depends on `prerequisite`.

        Implementations must silently refuse an edge that would introduce a
        cycle rather than raise, since a cycle would make topological sort
        impossible.
        """
        ...

    def topics(self) -> list[str]:
        """All known topic names."""
        ...

    def prerequisites_of(self, topic: str) -> list[str]:
        """Direct prerequisites of a topic (not transitive)."""
        ...
