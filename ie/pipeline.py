"""Orchestration du pipeline : collecte -> stockage -> index vectoriel.

C'est la brique « pipeline orchestré » de la plateforme : chaque étape
est tracée (``run_report``), le rechargement est idempotent, et la
même séquence d'étapes est exécutée par la CLI, Airflow (optionnel,
voir ``dags/ie_pipeline.py``) ou manuellement.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .config import Settings
from .connectors import Connector
from .index import VectorRecord, VectorStore
from .nlp import TfIdfLsaEmbedder
from .storage import DocumentStore


@dataclass
class PipelineReport:
    """Compte-rendu d'une exécution (à afficher / logger / envoyer)."""

    steps: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    def log(self, step: str) -> None:
        self.steps.append(step)

    def summary(self) -> str:
        lines = ["Étapes :"]
        lines += [f"  - {s}" for s in self.steps]
        lines.append("Compteurs :")
        lines += [f"  {k}: {v}" for k, v in sorted(self.counts.items())]
        if self.errors:
            lines.append("Erreurs (non bloquantes) :")
            lines += [f"  ! {e}" for e in self.errors]
        return "\n".join(lines)


def collect(
    connectors: list[Connector],
    store: DocumentStore,
    max_items: int = 30,
    report: PipelineReport | None = None,
) -> list:
    """Étape 1 : collecte via tous les connecteurs (une erreur ne bloque pas les autres)."""
    report = report or PipelineReport()
    all_docs = []
    for connector in connectors:
        try:
            docs = connector.fetch()
            docs = docs[:max_items]
            all_docs.extend(docs)
            report.counts[f"collect.{connector.name}"] = len(docs)
            report.log(f"collecte {connector.name}: {len(docs)} documents")
        except Exception as exc:  # noqa: BLE001 - on continue sur erreur de source
            report.errors.append(f"{connector.name}: {exc}")
            report.log(f"collecte {connector.name}: ERREUR ({exc})")
    return all_docs


def persist(docs, store: DocumentStore, report: PipelineReport | None = None) -> int:
    """Étape 2 : stockage idempotent (raw)."""
    report = report or PipelineReport()
    n = store.upsert(docs)
    report.counts["persist"] = n
    report.log(f"stockage raw: {n} documents (idempotent)")
    return n


def embed_and_index(
    store: DocumentStore,
    vector_path: Path,
    embedder: TfIdfLsaEmbedder | None = None,
    report: PipelineReport | None = None,
) -> tuple[TfIdfLsaEmbedder, VectorStore]:
    """Étape 3 : embeddings + index vectoriel (fit sur le corpus complet)."""
    report = report or PipelineReport()
    docs = store.fetch_all()
    texts = [d.text for d in docs]
    if not texts:
        report.errors.append("corpus vide : impossible de calculer les embeddings")
        return (embedder or TfIdfLsaEmbedder()), VectorStore()
    embedder = embedder or TfIdfLsaEmbedder()
    embedder.fit(texts)
    vectors = embedder.encode(texts)
    store_vectors = VectorStore.load(vector_path)
    records = [
        VectorRecord(
            doc_id=d.doc_id,
            vector=vectors[i],
            payload={
                "title": d.title,
                "source": d.source,
                "url": d.url,
                "published_at": d.published_at,
                "tags": d.tags,
            },
        )
        for i, d in enumerate(docs)
    ]
    store_vectors.add(records)
    store_vectors.save(vector_path)
    import joblib

    joblib.dump(embedder, vector_path.parent / "embedder.joblib")
    report.counts["index"] = len(records)
    report.log(f"index vectoriel: {len(records)} vecteurs, dim={embedder.dim} -> {vector_path.name}")
    return embedder, store_vectors


def run_pipeline(
    connectors: list[Connector],
    data_dir: Path,
    settings: Settings | None = None,
    max_items: int | None = None,
) -> PipelineReport:
    """Pipeline complet : collecte -> stockage -> index."""
    settings = settings or Settings()
    max_items = max_items or settings.max_items_per_source
    db_path = data_dir / "documents.db"
    vector_path = data_dir / "vectors.jsonl"

    report = PipelineReport()
    store = DocumentStore(db_path)
    try:
        docs = collect(connectors, store, max_items=max_items, report=report)
        persist(docs, store, report=report)
        embed_and_index(store, vector_path, report=report)
    finally:
        store.close()
    return report
