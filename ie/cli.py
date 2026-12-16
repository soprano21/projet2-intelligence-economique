"""Interface en ligne de commande de la plateforme.

Usage :
    python -m ie.cli ingest [--offline] [--max-items N]
    python -m ie.cli index
    python -m ie.cli search "intelligence artificielle" [-k 5] [--source S]
    python -m ie.cli report [--topics N]
    python -m ie.cli stats
"""

from __future__ import annotations

import argparse
import json
import sys

from .analysis import AnalysisEngine
from .config import PROJECT_ROOT, Settings, get_settings
from .connectors import DatagouvConnector, RssConnector, get_default_rss_sources
from .index import VectorStore
from .llm import LlmClient
from .models import Document
from .pipeline import PipelineReport, collect, embed_and_index, persist
from .storage import DocumentStore

DATA_DIR = PROJECT_ROOT / "data"
SAMPLE_DIR = PROJECT_ROOT / "sample_data"


def _build_connectors() -> list:
    connectors: list = []
    for source_name, source_url in get_default_rss_sources():
        connectors.append(RssConnector(source_url=source_url, source_name=source_name))
    connectors.append(DatagouvConnector())
    return connectors


def _offline_documents() -> list[Document]:
    """Documents hors ligne depuis les snapshots de ``sample_data/``."""
    docs: list[Document] = []
    datagouv_file = SAMPLE_DIR / "datagouv_economie.json"
    if datagouv_file.exists():
        payload = json.loads(datagouv_file.read_text(encoding="utf-8"))
        docs.extend(DatagouvConnector().parse(payload, "économie"))
    for rss_file in sorted(SAMPLE_DIR.glob("rss_*.xml")):
        name = rss_file.stem.removeprefix("rss_")
        connector = RssConnector(source_url=f"file://{rss_file}", source_name=name)
        docs.extend(connector.parse(rss_file.read_bytes(), name))
    return docs


def _llm_client(settings: Settings) -> LlmClient | None:
    if not settings.llm_configured:
        return None
    return LlmClient(settings.llm_base_url, settings.llm_api_key, settings.llm_model)


def _load_engine(settings: Settings) -> AnalysisEngine:
    import joblib

    embedder_path = DATA_DIR / "embedder.joblib"
    if not embedder_path.exists():
        raise FileNotFoundError(
            "Index introuvable : lancez d'abord `python -m ie.cli ingest` (ou `ingest --offline`)."
        )
    embedder = joblib.load(embedder_path)
    vector_store = VectorStore.load(DATA_DIR / "vectors.jsonl")
    return AnalysisEngine(DATA_DIR, embedder, vector_store, settings, llm=_llm_client(settings))


# ----------------------------------------------------------------- cmds
def cmd_ingest(args: argparse.Namespace) -> int:
    report = PipelineReport()
    store = DocumentStore(DATA_DIR / "documents.db")
    total = 0
    try:
        if args.offline:
            docs = _offline_documents()
            report.log(f"collecte offline: {len(docs)} documents depuis sample_data/")
            persist(docs, store, report=report)
        else:
            docs = collect(_build_connectors(), store, max_items=args.max_items, report=report)
            persist(docs, store, report=report)
        embed_and_index(store, DATA_DIR / "vectors.jsonl", report=report)
        total = sum(store.counts_by_source().values())
    finally:
        store.close()
    print(report.summary())
    print(f"[ingest] total en base : {total} documents")
    return 0 if total > 0 else 1


def cmd_index(args: argparse.Namespace) -> int:
    report = PipelineReport()
    store = DocumentStore(DATA_DIR / "documents.db")
    try:
        embed_and_index(store, DATA_DIR / "vectors.jsonl", report=report)
    finally:
        store.close()
    print(report.summary())
    return 0 if "index" in report.counts else 1


def cmd_search(args: argparse.Namespace) -> int:
    settings = get_settings()
    engine = _load_engine(settings)
    answer = engine.answer_query(args.query, k=args.k, source=args.source)
    print(answer)
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    settings = get_settings()
    engine = _load_engine(settings)
    out = DATA_DIR / "report.md"
    report = engine.build_report(n_topics=args.topics, path=out)
    print(report)
    print(f"\n[report] enregistré dans {out}")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    store = DocumentStore(DATA_DIR / "documents.db")
    try:
        counts = store.counts_by_source()
    finally:
        store.close()
    total = sum(counts.values())
    if total == 0:
        print("Aucun document en base — lancez d'abord : python -m ie.cli ingest")
        return 1
    print(f"Total : {total} documents")
    for source, count in sorted(counts.items()):
        print(f"  {source}: {count}")
    return 0


# ----------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ie", description="Plateforme d'intelligence économique")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ingest = sub.add_parser("ingest", help="collecte + stockage + index")
    p_ingest.add_argument("--offline", action="store_true", help="utilise sample_data/ (sans réseau)")
    p_ingest.add_argument("--max-items", type=int, default=None, help="max documents par source")
    p_ingest.set_defaults(func=cmd_ingest)

    sub.add_parser("index", help="recalcule les embeddings et l'index").set_defaults(func=cmd_index)

    p_search = sub.add_parser("search", help="recherche sémantique + synthèse")
    p_search.add_argument("query")
    p_search.add_argument("-k", type=int, default=5)
    p_search.add_argument("--source", default=None)
    p_search.set_defaults(func=cmd_search)

    p_report = sub.add_parser("report", help="digest Markdown (thèmes, KPI)")
    p_report.add_argument("--topics", type=int, default=4)
    p_report.set_defaults(func=cmd_report)

    sub.add_parser("stats", help="compteurs par source").set_defaults(func=cmd_stats)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
