"""SQLite-backed storage for ingested resources.

Week 1 added raw ingestion. Week 2 adds LLM-generated enrichment (summary,
key points, category) as columns on the same row, set in a second pass after
ingestion so a slow/unavailable LLM never blocks saving the raw content.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB_PATH = Path("knowledge.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL UNIQUE,
    source_type TEXT NOT NULL,
    title TEXT,
    content TEXT NOT NULL,
    added_at TEXT NOT NULL,
    summary TEXT,
    key_points TEXT,
    category TEXT,
    is_new_category INTEGER
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource_id INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    embedding TEXT NOT NULL
);
"""

# Columns added after the original Week 1 schema. Added via ALTER TABLE so an
# existing knowledge.db from Week 1 keeps working without manual migration.
_ENRICHMENT_COLUMNS = {
    "summary": "TEXT",
    "key_points": "TEXT",
    "category": "TEXT",
    "is_new_category": "INTEGER",
}


@dataclass
class Resource:
    url: str
    source_type: str
    title: str | None
    content: str
    added_at: str
    id: int | None = None
    summary: str | None = None
    key_points: list[str] = field(default_factory=list)
    category: str | None = None
    is_new_category: bool = False


@dataclass
class Chunk:
    id: int
    resource_id: int
    chunk_index: int
    text: str
    embedding: list[float]


class ResourceStore:
    """Thin wrapper around a SQLite database of ingested resources."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.executescript(SCHEMA)
        self._migrate_enrichment_columns()
        self._conn.commit()

    def _migrate_enrichment_columns(self) -> None:
        existing = {row[1] for row in self._conn.execute("PRAGMA table_info(resources)")}
        for column, sql_type in _ENRICHMENT_COLUMNS.items():
            if column not in existing:
                self._conn.execute(f"ALTER TABLE resources ADD COLUMN {column} {sql_type}")

    def add(self, url: str, source_type: str, title: str | None, content: str) -> Resource:
        added_at = datetime.now(timezone.utc).isoformat()
        cursor = self._conn.execute(
            "INSERT OR REPLACE INTO resources (url, source_type, title, content, added_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (url, source_type, title, content, added_at),
        )
        self._conn.commit()
        return Resource(
            id=cursor.lastrowid,
            url=url,
            source_type=source_type,
            title=title,
            content=content,
            added_at=added_at,
        )

    def set_enrichment(
        self,
        resource_id: int,
        summary: str,
        key_points: list[str],
        category: str,
        is_new_category: bool,
    ) -> None:
        self._conn.execute(
            "UPDATE resources SET summary = ?, key_points = ?, category = ?, is_new_category = ? "
            "WHERE id = ?",
            (summary, json.dumps(key_points), category, int(is_new_category), resource_id),
        )
        self._conn.commit()

    def list(self) -> list[Resource]:
        rows = self._conn.execute(
            "SELECT id, url, source_type, title, content, added_at, "
            "summary, key_points, category, is_new_category "
            "FROM resources ORDER BY added_at"
        ).fetchall()
        return [self._row_to_resource(r) for r in rows]

    @staticmethod
    def _row_to_resource(row: tuple) -> Resource:
        return Resource(
            id=row[0],
            url=row[1],
            source_type=row[2],
            title=row[3],
            content=row[4],
            added_at=row[5],
            summary=row[6],
            key_points=json.loads(row[7]) if row[7] else [],
            category=row[8],
            is_new_category=bool(row[9]),
        )

    def replace_chunks(
        self, resource_id: int, chunk_texts: list[str], embeddings: list[list[float]]
    ) -> None:
        """Replace all stored chunks for a resource (idempotent re-embedding)."""
        self._conn.execute("DELETE FROM chunks WHERE resource_id = ?", (resource_id,))
        self._conn.executemany(
            "INSERT INTO chunks (resource_id, chunk_index, text, embedding) VALUES (?, ?, ?, ?)",
            [
                (resource_id, index, text, json.dumps(embedding))
                for index, (text, embedding) in enumerate(zip(chunk_texts, embeddings))
            ],
        )
        self._conn.commit()

    def all_chunks(self) -> list[Chunk]:
        rows = self._conn.execute(
            "SELECT id, resource_id, chunk_index, text, embedding FROM chunks"
        ).fetchall()
        return [
            Chunk(
                id=row[0],
                resource_id=row[1],
                chunk_index=row[2],
                text=row[3],
                embedding=json.loads(row[4]),
            )
            for row in rows
        ]

    def close(self) -> None:
        self._conn.close()
