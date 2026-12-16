"""Analyse : synthèse sémantique (RAG optionnel) et digest Markdown.

- ``answer_query`` : recherche top-k + synthèse (LLM si configuré,
  sinon résumé extractif déterministe — le service reste disponible hors ligne).
- ``build_report`` : digest périodique (thèmes LSA, documents clés, KPI)
  exporté en Markdown.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .config import Settings
from .index import VectorStore
from .llm import ExtractiveSummarizer, LlmClient
from .nlp import TfIdfLsaEmbedder
from .storage import DocumentStore

_SYSTEM_PROMPT = (
    "Vous êtes un analyste en intelligence économique. À partir UNIQUEMENT du "
    "contexte fourni (extraits de sources datées), rédigez une synthèse claire "
    "en français : 1) points clés, 2) signaux faibles / faits notables, "
    "3) points de vigilance. Citez les sources sous forme [n] en fin de "
    "synthèse. Ne rien inventer au-delà du contexte."
)


class AnalysisEngine:
    """Moteur d'analyse : recherche vectorielle + synthèse + digest."""

    def __init__(
        self,
        data_dir: Path,
        embedder: TfIdfLsaEmbedder,
        vector_store: VectorStore,
        settings: Settings,
        llm: LlmClient | None = None,
    ) -> None:
        self.data_dir = data_dir
        self.embedder = embedder
        self.vector_store = vector_store
        self.settings = settings
        self.llm = llm
        self.summarizer = ExtractiveSummarizer()

    # ------------------------------------------------------------ search
    def search(self, query: str, k: int = 5, source: str | None = None) -> list[tuple[float, dict]]:
        try:
            vector = self.embedder.encode_one(query)
        except RuntimeError:
            # embedder non fit (corpus vide) : pas de recherche possible
            return []
        return self.vector_store.search(vector, k=k, filter_source=source)

    # -------------------------------------------------------------- RAG
    def answer_query(self, query: str, k: int = 5, source: str | None = None) -> str:
        hits = self.search(query, k=k, source=source)
        if not hits:
            # Aucun recouvrement lexical avec le vocabulaire indexé :
            # dégradation gracieuse vers les documents les plus récents.
            recent = self._recent_documents(k)
            if not recent:
                return f"Aucun document pertinent trouvé pour : {query!r}"
            lines = [
                f"Aucun document sémantiquement pertinent pour : « {query} » "
                f"(termes absents du vocabulaire indexé).",
                "",
                "Documents les plus récents du corpus :",
            ]
            for n, payload in enumerate(recent, start=1):
                date = (payload.get("published_at") or "")[:10]
                lines.append(f"{n}. {payload.get('title', '(sans titre)')} ({payload.get('source', '?')}, {date})")
            return "\n".join(lines)
        context, citations = self._format_context(hits)
        if self.settings.llm_configured and self.llm is not None:
            try:
                return self.llm.chat(
                    _SYSTEM_PROMPT,
                    f"Question : {query}\n\nContexte :\n{context}",
                )
            except RuntimeError:
                pass  # dégradation gracieuse : synthèse extractive
        return self._extractive_answer(query, hits, citations)

    def _recent_documents(self, k: int) -> list[dict]:
        """Les k documents les plus récents (fallback sans match sémantique)."""
        store = DocumentStore(self.data_dir / "documents.db")
        try:
            docs = store.fetch_all()
        finally:
            store.close()
        docs.sort(key=lambda d: d.published_at or "", reverse=True)
        return [
            {
                "title": d.title,
                "source": d.source,
                "url": d.url,
                "published_at": d.published_at,
            }
            for d in docs[:k]
        ]

    def _format_context(self, hits: list[tuple[float, dict]]) -> tuple[str, list[str]]:
        context_blocks: list[str] = []
        citations: list[str] = []
        for n, (score, payload) in enumerate(hits, start=1):
            snippet = payload.get("title", "")
            date = payload.get("published_at") or "date inconnue"
            context_blocks.append(f"[{n}] (score {score:.3f}) {snippet} ({payload.get('source', '?')}, {date})")
            citations.append(f"[{n}] {payload.get('source', '?')} — {payload.get('url', '')}")
        return "\n".join(context_blocks), citations

    def _extractive_answer(self, query: str, hits: list[tuple[float, dict]], citations: list[str]) -> str:
        top_score, top_payload = hits[0]
        top_terms = self.embedder.top_terms(query)
        summary = self.summarizer.summarize(top_payload.get("title", ""), top_terms)
        lines = [f"**Synthèse (mode hors ligne) pour : « {query} »**", ""]
        lines.append(f"Document le plus pertinent (similarité {top_score:.3f}) : {summary}")
        lines.append("")
        lines.append("Documents pertinents :")
        for n, (score, payload) in enumerate(hits, start=1):
            date = (payload.get("published_at") or "")[:10]
            lines.append(
                f"{n}. {payload.get('title', '(sans titre)')} "
                f"({payload.get('source', '?')}, {date}, {score:.3f})"
            )
        return "\n".join(lines)

    # ----------------------------------------------------------- digest
    def build_report(self, n_topics: int = 4, top_per_topic: int = 3,
                     path: Path | None = None) -> str:
        store = DocumentStore(self.data_dir / "documents.db")
        try:
            docs = store.fetch_all()
            counts = store.counts_by_source()
        finally:
            store.close()

        topics = self.embedder.topic_terms(n_topics=n_topics, n_terms=4)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        lines: list[str] = [
            "# Digest d'intelligence économique",
            f"_Généré le {now} — corpus de {len(docs)} documents._",
            "",
            "## Corpus",
            "",
        ]
        for source, count in sorted(counts.items()):
            lines.append(f"- **{source}** : {count} documents")
        lines += ["", "## Thèmes détectés (LSA)", ""]

        for t_idx, terms in enumerate(topics, start=1):
            theme = " · ".join(terms[:3]) if terms else f"axe {t_idx}"
            lines.append(f"### Thème {t_idx} — {theme}")
            lines.append("")
            top = self._topic_documents(t_idx, top_per_topic)
            for rank, (score, payload) in enumerate(top, start=1):
                date = (payload.get("published_at") or "")[:10]
                lines.append(
                    f"{rank}. {payload.get('title', '(sans titre)')} "
                    f"({payload.get('source', '?')}, {date}, {score:.3f})"
                )
            lines.append("")

        lines.append("## KPI de fraîcheur")
        lines.append("")
        lines.append(f"- Documents au total : {len(docs)}")
        dates = [d.published_at for d in docs if d.published_at]
        if dates:
            lines.append(f"- Document le plus récent : {max(dates)[:10]}")
            lines.append(f"- Document le plus ancien : {min(dates)[:10]}")
        lines.append("")
        lines.append("> Généré automatiquement par `ie.cli report`.")
        report = "\n".join(lines)
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(report, encoding="utf-8")
        return report

    def _topic_documents(self, topic_index: int, top_n: int) -> list[tuple[float, dict]]:
        """Documents les plus alignés sur un axe LSA.

        Méthode : le « prototype » du thème = concaténation de ses termes
        caractéristiques, encodé puis comparé au reste du corpus.
        """
        topics = self.embedder.topic_terms(n_topics=topic_index + 1, n_terms=8)
        if not topics or not topics[topic_index]:
            return []
        prototype = self.embedder.encode_one(" ".join(topics[topic_index]))
        return self.vector_store.search(prototype, k=top_n)
