"""Tests du moteur d'analyse (recherche, synthèse hors ligne, digest)."""

from __future__ import annotations

from ie.analysis import AnalysisEngine
from ie.config import Settings
from ie.index import VectorRecord, VectorStore
from ie.llm import ExtractiveSummarizer
from ie.models import Document
from ie.nlp import TfIdfLsaEmbedder
from ie.storage import DocumentStore

CORPUS = [
    ("eco", "L'inflation ralentit en zone euro", "La BCE maintient ses taux. L'inflation repasse sous les 2%.", "https://ex.fr/i1", "2026-12-01T08:00:00"),
    ("eco", "La croissance au T4 meilleure qu'attendu", "Le PIB progresse de 0,4% au quatrième trimestre.", "https://ex.fr/i2", "2026-12-05T08:00:00"),
    ("tech", "Nouveau modèle de langage open source", "Le modèle rivalise avec les systèmes propriétaires en compréhension.", "https://ex.fr/i3", "2026-12-10T08:00:00"),
    ("tech", "L'IA générative arrive dans les entrepôts de données", "Des outils d'indexation sémantique s'intègrent aux pipelines.", "https://ex.fr/i4", "2026-12-12T08:00:00"),
]


def _build(tmp_path):
    store = DocumentStore(tmp_path / "documents.db")
    docs = [Document(source=s, title=t, body=b, url=u, published_at=d, tags=[]) for s, t, b, u, d in CORPUS]
    store.upsert(docs)
    embedder = TfIdfLsaEmbedder(n_components=4, max_features=2000)
    embedder.fit([d.text for d in docs])
    vectors = embedder.encode([d.text for d in docs])
    vs = VectorStore()
    vs.add(
        [
            VectorRecord(
                doc_id=d.doc_id,
                vector=vectors[i],
                payload={"title": d.title, "source": d.source, "url": d.url, "published_at": d.published_at, "tags": []},
            )
            for i, d in enumerate(docs)
        ]
    )
    settings = Settings()
    settings.llm_base_url = ""
    settings.llm_api_key = ""
    settings.llm_model = ""
    engine = AnalysisEngine(tmp_path, embedder, vs, settings)
    return store, engine


def test_search_relevance(tmp_path):
    store, engine = _build(tmp_path)
    hits = engine.search("inflation taux BCE", k=2)
    assert hits
    assert "inflation" in hits[0][1]["title"].lower()
    store.close()


def test_answer_query_offline_mode(tmp_path):
    store, engine = _build(tmp_path)
    answer = engine.answer_query("croissance PIB", k=3)
    assert "Aucun document" not in answer
    assert "croissance" in answer.lower()
    assert "hors ligne" in answer.lower()
    store.close()


def test_answer_query_no_semantic_match_falls_back_to_recent(tmp_path):
    store, engine = _build(tmp_path)
    answer = engine.answer_query("zzzzqqq xxyywwoopp", k=3)
    assert "Aucun document sémantiquement pertinent" in answer
    assert "Documents les plus récents" in answer
    store.close()


def test_answer_query_empty_corpus(tmp_path):
    from ie.config import Settings
    from ie.index import VectorStore
    from ie.nlp import TfIdfLsaEmbedder

    data_dir = tmp_path / "empty"
    data_dir.mkdir()
    settings = Settings()
    settings.llm_base_url = ""
    settings.llm_api_key = ""
    settings.llm_model = ""
    engine = AnalysisEngine(data_dir, TfIdfLsaEmbedder(), VectorStore(), settings)
    answer = engine.answer_query("n'importe quoi", k=3)
    assert "Aucun document pertinent trouvé" in answer


def test_build_report(tmp_path):
    store, engine = _build(tmp_path)
    out = tmp_path / "report.md"
    report = engine.build_report(n_topics=2, path=out)
    assert out.exists()
    assert "# Digest d'intelligence économique" in report
    assert "## Thèmes détectés (LSA)" in report
    assert "Thème 1" in report
    assert "## KPI de fraîcheur" in report
    assert "eco" in report and "tech" in report
    store.close()


def test_extractive_summarizer_short_text():
    s = ExtractiveSummarizer()
    assert s.summarize("") == ""
    out = s.summarize("Une phrase assez longue pour être retenue par le résumé. Une deuxième phrase longue pour compléter.")
    assert out  # non vide


def test_extractive_summarizer_picks_long_enough_sentences():
    s = ExtractiveSummarizer(max_sentences=1)
    text = "Phrase trop courte. " * 5 + "Ceci est une phrase beaucoup plus longue qui sera retenue par le système de résumé."
    out = s.summarize(text)
    assert "beaucoup plus longue" in out
