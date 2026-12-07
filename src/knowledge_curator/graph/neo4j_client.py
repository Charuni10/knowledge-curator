"""Neo4j-backed topic graph. Optional: only imports `neo4j` when actually used.

Reuses the resume's actual Graph-RAG experience, just with a public/local
Neo4j instance instead of Autodesk's. Expects a running Neo4j (e.g. via
`docker run -p 7474:7474 -p 7687:7687 neo4j`).
"""

from __future__ import annotations

import os


class Neo4jGraphClient:
    def __init__(
        self,
        uri: str | None = None,
        user: str | None = None,
        password: str | None = None,
    ):
        try:
            from neo4j import GraphDatabase
        except ImportError as exc:
            raise RuntimeError(
                "the neo4j package is required for Neo4jGraphClient — install it with "
                "`pip install neo4j`"
            ) from exc

        uri = uri or os.environ.get("NEO4J_URI", "bolt://localhost:7687")
        user = user or os.environ.get("NEO4J_USER", "neo4j")
        password = password or os.environ.get("NEO4J_PASSWORD")
        if not password:
            raise RuntimeError("NEO4J_PASSWORD is not set")

        self._driver = GraphDatabase.driver(uri, auth=(user, password))
        with self._driver.session() as session:
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (t:Topic) REQUIRE t.name IS UNIQUE")

    def add_topic(self, name: str) -> None:
        with self._driver.session() as session:
            session.run("MERGE (:Topic {name: $name})", name=name)

    def add_prerequisite(self, topic: str, prerequisite: str) -> None:
        if topic == prerequisite:
            return
        with self._driver.session() as session:
            # A path check mirrors MemoryGraphClient's cycle refusal: don't add
            # topic -> prerequisite if prerequisite already depends on topic.
            result = session.run(
                "MATCH p = (pre:Topic {name: $prerequisite})-[:REQUIRES*]->(t:Topic {name: $topic}) "
                "RETURN count(p) AS cycle_count",
                topic=topic,
                prerequisite=prerequisite,
            )
            if result.single()["cycle_count"] > 0:
                return

            session.run(
                "MERGE (t:Topic {name: $topic}) "
                "MERGE (p:Topic {name: $prerequisite}) "
                "MERGE (t)-[:REQUIRES]->(p)",
                topic=topic,
                prerequisite=prerequisite,
            )

    def topics(self) -> list[str]:
        with self._driver.session() as session:
            result = session.run("MATCH (t:Topic) RETURN t.name AS name")
            return [record["name"] for record in result]

    def prerequisites_of(self, topic: str) -> list[str]:
        with self._driver.session() as session:
            result = session.run(
                "MATCH (:Topic {name: $topic})-[:REQUIRES]->(p:Topic) RETURN p.name AS name",
                topic=topic,
            )
            return sorted(record["name"] for record in result)

    def close(self) -> None:
        self._driver.close()
