"""SQLite-backed storage for ingested resources.

Minimal on purpose: this is the week-1 ingestion milestone. Summarization,
tagging, and the Neo4j study graph land in later milestones (see README).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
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
    added_at TEXT NOT NULL
);
"""


@dataclass
class Resource:
    url: str
    source_type: str
    title: str | None
    content: str
    added_at: str
    id: int | None = None


class ResourceStore:
    """Thin wrapper around a SQLite database of ingested resources."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.execute(SCHEMA)
        self._conn.commit()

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

    def list(self) -> list[Resource]:
        rows = self._conn.execute(
            "SELECT id, url, source_type, title, content, added_at FROM resources ORDER BY added_at"
        ).fetchall()
        return [
            Resource(id=r[0], url=r[1], source_type=r[2], title=r[3], content=r[4], added_at=r[5])
            for r in rows
        ]

    def close(self) -> None:
        self._conn.close()
