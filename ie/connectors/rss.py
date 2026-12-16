"""Connecteur RSS générique (actualités, blogs, flux publics)."""

from __future__ import annotations

import email.utils
import re
import xml.etree.ElementTree as ET

from ..models import Document
from .base import Connector

_TAG_RE = re.compile(r"<[^>]+>")
_HTML_ENTITIES = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&apos;": "'"}
_URL_RE = re.compile(r"https?://[^\s\"'<>()]+")


def strip_html(text: str) -> str:
    """Supprime les balises HTML et normalise l'espacement."""
    text = _TAG_RE.sub(" ", text or "")
    for entity, char in _HTML_ENTITIES.items():
        text = text.replace(entity, char)
    return re.sub(r"\s+", " ", text).strip()


def extract_domain(url: str) -> str:
    """Extrait le domaine (sans www.) d'une URL."""
    m = re.match(r"https?://([^/]+)", url or "")
    if not m:
        return ""
    host = m.group(1).lower()
    return host[4:] if host.startswith("www.") else host


def extract_urls(text: str) -> list[str]:
    """Extrait toutes les URLs d'un texte."""
    return _URL_RE.findall(text or "")


def get_default_rss_sources() -> list[tuple[str, str]]:
    """Sources RSS par défaut (flux publics, sans clé d'API).

    Pour ajouter une source : ajouter une ligne (nom, url) ici, ou créer
    un connecteur dédié dans ``ie/connectors/`` (voir README).
    """
    return [
        (
            "france24",
            "https://www.france24.com/fr/rss",
        ),
    ]


class RssConnector(Connector):
    """Connecteur à un flux RSS (ou Atom) donné."""

    name = "rss"

    def __init__(
        self,
        source_url: str,
        source_name: str | None = None,
        timeout: float = 20.0,
        max_items: int = 30,
        user_agent: str = "ie-platform/0.1 (contact: vous@exemple.fr)",
    ) -> None:
        self.source_url = source_url
        self.source_name = source_name or extract_domain(source_url)
        self.timeout = timeout
        self.max_items = max_items
        self.user_agent = user_agent

    def fetch(self) -> list[Document]:
        import requests

        resp = requests.get(
            self.source_url,
            timeout=self.timeout,
            headers={"User-Agent": self.user_agent},
        )
        resp.raise_for_status()
        return self.parse(resp.content, self.source_name)

    def parse(self, content: bytes, source_name: str | None = None) -> list[Document]:
        """Parse un flux RSS/Atom en Documents (testable hors ligne)."""
        source_name = source_name or self.source_name
        root = ET.fromstring(content)
        items = root.iter("item")
        items = list(items)
        if not items:  # essai Atom
            ns = {"a": "http://www.w3.org/2005/Atom"}
            items = root.findall("a:entry", ns)
        docs: list[Document] = []
        for item in items[: self.max_items]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if not link:
                link_elem = item.find("link")
                if link_elem is not None:
                    link = link_elem.get("href", "").strip()
            description = item.findtext("description") or item.findtext("summary") or ""
            published = item.findtext("pubDate") or item.findtext("a:updated",
                                                                 {"a": "http://www.w3.org/2005/Atom"})
            if not title or not link:
                continue
            published_iso = None
            if published:
                try:
                    published_iso = email.utils.parsedate_to_datetime(published.strip()).isoformat(
                        timespec="seconds"
                    )
                except (TypeError, ValueError):
                    published_iso = None
            docs.append(
                Document(
                    source=source_name,
                    title=title,
                    body=strip_html(description),
                    url=link,
                    published_at=published_iso,
                    tags=["actualite"],
                )
            )
        return docs
