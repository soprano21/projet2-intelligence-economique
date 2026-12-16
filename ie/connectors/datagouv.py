"""Connecteur API data.gouv.fr (catalogue des données publiques françaises).

API publique, sans clé : https://www.data.gouv.fr/api/1/
"""

from __future__ import annotations

from ..models import Document
from .base import Connector
from .rss import strip_html

API_BASE = "https://www.data.gouv.fr/api/1"
DEFAULT_QUERY = "économie"


class DatagouvConnector(Connector):
    """Connecteur au catalogue data.gouv.fr (API v1, sans clé)."""

    name = "datagouv"

    def __init__(
        self,
        query: str = DEFAULT_QUERY,
        page_size: int = 20,
        sort_by: str = "-last_update",
        timeout: float = 20.0,
        user_agent: str = "ie-platform/0.1 (contact: vous@exemple.fr)",
    ) -> None:
        self.query = query
        self.page_size = page_size
        self.sort_by = sort_by
        self.timeout = timeout
        self.user_agent = user_agent

    def fetch(self) -> list[Document]:
        import requests

        url = f"{API_BASE}/datasets/"
        params = {"q": self.query, "page_size": self.page_size, "order_by": self.sort_by}
        resp = requests.get(url, params=params, timeout=self.timeout, headers={"User-Agent": self.user_agent})
        resp.raise_for_status()
        return self.parse(resp.json(), self.query)

    def parse(self, payload: dict, query: str | None = None) -> list[Document]:
        """Parse une réponse de l'API en Documents (testable hors ligne)."""
        docs: list[Document] = []
        for item in payload.get("data", [])[: self.page_size]:
            title = (item.get("title") or "").strip()
            if not title:
                continue
            description = item.get("description") or item.get("description_short") or ""
            page = item.get("page") or item.get("uri") or ""
            tags = list(item.get("tags") or [])
            if "jeu-de-donnees" not in tags:
                tags.append("jeu-de-donnees")
            docs.append(
                Document(
                    source="data.gouv.fr",
                    title=title,
                    body=strip_html(description),
                    url=page,
                    published_at=item.get("last_update") or item.get("created_at"),
                    tags=tags,
                )
            )
        return docs

    def search_datasets_raw(self, query: str, page_size: int = 10) -> list[dict]:
        """Retourne les jeux de données bruts (utile pour l'analyse de veille)."""
        import requests

        url = f"{API_BASE}/datasets/"
        params = {"q": query, "page_size": page_size, "order_by": "-last_update"}
        resp = requests.get(url, params=params, timeout=self.timeout, headers={"User-Agent": self.user_agent})
        resp.raise_for_status()
        return resp.json().get("data", [])
