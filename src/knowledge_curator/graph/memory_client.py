"""Free, dependency-free topic graph backed by a JSON file. Default backend.

No Neo4j/Docker required — good enough for a single-user study-path graph,
and keeps the project fully runnable with zero external services.
"""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_GRAPH_PATH = Path("graph.json")


class MemoryGraphClient:
    def __init__(self, path: Path | str = DEFAULT_GRAPH_PATH):
        self.path = Path(path)
        self._prereqs: dict[str, set[str]] = {}
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self._prereqs = {topic: set(prereqs) for topic, prereqs in data.items()}

    def _save(self) -> None:
        data = {topic: sorted(prereqs) for topic, prereqs in self._prereqs.items()}
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _depends_on(self, a: str, b: str, seen: set[str] | None = None) -> bool:
        """True if `a` already (transitively) depends on `b`."""
        seen = seen or set()
        if a in seen:
            return False
        seen.add(a)
        for prereq in self._prereqs.get(a, ()):
            if prereq == b or self._depends_on(prereq, b, seen):
                return True
        return False

    def add_topic(self, name: str) -> None:
        if name not in self._prereqs:
            self._prereqs[name] = set()
            self._save()

    def add_prerequisite(self, topic: str, prerequisite: str) -> None:
        if topic == prerequisite:
            return

        self._prereqs.setdefault(topic, set())
        self._prereqs.setdefault(prerequisite, set())

        # Adding topic -> prerequisite would create a cycle if prerequisite
        # already (transitively) depends on topic. Refuse silently.
        if self._depends_on(prerequisite, topic):
            self._save()
            return

        self._prereqs[topic].add(prerequisite)
        self._save()

    def topics(self) -> list[str]:
        return list(self._prereqs.keys())

    def prerequisites_of(self, topic: str) -> list[str]:
        return sorted(self._prereqs.get(topic, set()))
