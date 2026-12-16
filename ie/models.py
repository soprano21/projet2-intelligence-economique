"""Modèles de données partagés par toute la plateforme."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Document:
    """Un document brut collecté depuis une source."""

    source: str
    title: str
    body: str
    url: str
    published_at: str | None = None
    language: str = "fr"
    tags: list[str] = field(default_factory=list)
    fetched_at: str = field(default_factory=_utcnow_iso)

    @property
    def doc_id(self) -> str:
        """Identifiant stable (hash de l'URL) pour le rechargement idempotent."""
        import hashlib

        return hashlib.sha1(self.url.encode("utf-8")).hexdigest()

    @property
    def text(self) -> str:
        """Texte complet utilisé pour l'indexation."""
        return f"{self.title}\n{self.body}".strip()
