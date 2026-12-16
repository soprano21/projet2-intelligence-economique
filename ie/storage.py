"""Persistance des documents bruts (SQLite, rechargement idempotent)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .models import Document

_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    doc_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    url TEXT NOT NULL,
    published_at TEXT,
    tags TEXT NOT NULL DEFAULT '[]',
    ingested_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_documents_source ON documents(source);
"""


class DocumentStore:
    """Base SQLite des documents collectés (zone raw, idempotente)."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def upsert(self, documents: list[Document]) -> int:
        """Insère ou met à jour (clé = doc_id). Retourne le nombre traité."""
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rows = [
            (
                d.doc_id,
                d.source,
                d.title,
                d.body,
                d.url,
                d.published_at,
                json.dumps(d.tags, ensure_ascii=False),
                now,
            )
            for d in documents
        ]
        self._conn.executemany(
            """
            INSERT INTO documents (doc_id, source, title, body, url, published_at, tags, ingested_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(doc_id) DO UPDATE SET
                title = excluded.title,
                body = excluded.body,
                url = excluded.url,
                published_at = excluded.published_at,
                tags = excluded.tags,
                ingested_at = excluded.ingested_at
            """,
            rows,
        )
        self._conn.commit()
        return len(rows)

    def fetch_all(self) -> list[Document]:
        cursor = self._conn.execute(
            "SELECT doc_id, source, title, body, url, published_at, tags FROM documents ORDER BY doc_id"
        )
        docs: list[Document] = []
        for row in cursor.fetchall():
            doc = Document(
                source=row[1],
                title=row[2],
                body=row[3],
                url=row[4],
                published_at=row[5],
                tags=json.loads(row[6]),
            )
            docs.append(doc)
        return docs

    def counts_by_source(self) -> dict[str, int]:
        cursor = self._conn.execute("SELECT source, COUNT(*) FROM documents GROUP BY source ORDER BY source")
        return {source: count for source, count in cursor.fetchall()}

    def close(self) -> None:
        self._conn.close()
