"""Store vectoriel : recherche par similarité de cosinus.

Implémentation simple, déterministe et testable hors ligne (numpy).
L'index peut être sérialisé (JSONL) pour être rechargé sans recalc.
Un template SQL ``sql/pgvector.sql`` montre la migration vers une base
vectorielle production (PostgreSQL + pgvector / Qdrant / Weaviate).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np


@dataclass
class VectorRecord:
    """Un document embarqué : vecteur + métadonnées."""

    doc_id: str
    vector: np.ndarray
    payload: dict = field(default_factory=dict)


class VectorStore:
    """Index mémoire avec recherche top-k par cosinus + persistance JSONL."""

    def __init__(self) -> None:
        self._ids: list[str] = []
        self._matrix: np.ndarray | None = None
        self._payloads: list[dict] = []

    # ---------------------------------------------------------------- add
    def add(self, records: list[VectorRecord]) -> int:
        """Ajoute des enregistrements (idempotent sur ``doc_id``)."""
        if not records:
            return 0
        existing = {rid: i for i, rid in enumerate(self._ids)}
        for rec in records:
            if rec.doc_id in existing:
                i = existing[rec.doc_id]
                self._matrix[i] = rec.vector
                self._payloads[i] = rec.payload
            else:
                existing[rec.doc_id] = len(self._ids)
                self._ids.append(rec.doc_id)
                self._payloads.append(rec.payload)
                if self._matrix is None:
                    self._matrix = rec.vector.reshape(1, -1)
                else:
                    self._matrix = np.vstack([self._matrix, rec.vector.reshape(1, -1)])
        return len(records)

    def __len__(self) -> int:
        return len(self._ids)

    @property
    def ids(self) -> list[str]:
        return list(self._ids)

    # ------------------------------------------------------------- search
    def search(self, query_vector: np.ndarray, k: int = 5,
               filter_source: str | None = None) -> list[tuple[float, dict]]:
        """Top-k documents les plus proches (cosinus). Retourne [(score, payload)]."""
        if self._matrix is None or len(self) == 0:
            return []
        q = np.asarray(query_vector, dtype=np.float64).reshape(1, -1)
        scores = (self._matrix @ q.T).ravel()
        idx = np.argsort(scores)[::-1]
        results: list[tuple[float, dict]] = []
        for i in idx:
            if scores[i] <= 0:
                break
            payload = self._payloads[i]
            if filter_source is not None and payload.get("source") != filter_source:
                continue
            results.append((float(scores[i]), payload))
            if len(results) >= k:
                break
        return results

    # -------------------------------------------------------- persistence
    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fh:
            for i, doc_id in enumerate(self._ids):
                vec = self._matrix[i] if self._matrix is not None else np.zeros(0)
                fh.write(json.dumps(
                    {"doc_id": doc_id, "vector": vec.tolist(), "payload": self._payloads[i]},
                    ensure_ascii=False,
                ) + "\n")

    @classmethod
    def load(cls, path: Path) -> "VectorStore":
        store = cls()
        if not path.exists():
            return store
        records: list[VectorRecord] = []
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                records.append(VectorRecord(
                    doc_id=obj["doc_id"],
                    vector=np.asarray(obj["vector"], dtype=np.float64),
                    payload=obj.get("payload", {}),
                ))
        store.add(records)
        return store
