"""DAG Airflow (optionnel) : orchestration du pipeline d'intelligence économique.

Le pipeline peut aussi tourner sans Airflow (CLI / cron / Docker) : ce DAG
montre comment l'orchestrer quand on dispose d'un cluster (montée en charge,
planification quotidienne, alerting).

Prérequis : le package `ie` installable (pip install -e .) et accessible
depuis les workers Airflow.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

DEFAULT_ARGS = {
    "owner": "data",
    "depends_on_past": False,
    "start_date": datetime(2026, 1, 1),
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}


def _ingest(**_) -> None:
    from ie.cli import DATA_DIR, _build_connectors
    from ie.pipeline import PipelineReport, collect, embed_and_index, persist
    from ie.storage import DocumentStore

    report = PipelineReport()
    store = DocumentStore(DATA_DIR / "documents.db")
    try:
        docs = collect(_build_connectors(), store, max_items=30, report=report)
        persist(docs, store, report=report)
        embed_and_index(store, DATA_DIR / "vectors.jsonl", report=report)
    finally:
        store.close()
    if report.errors:
        print(report.summary())


def _report(**_) -> None:
    import joblib

    from ie.analysis import AnalysisEngine
    from ie.cli import DATA_DIR, _llm_client
    from ie.config import get_settings
    from ie.index import VectorStore

    settings = get_settings()
    embedder = joblib.load(DATA_DIR / "embedder.joblib")
    vector_store = VectorStore.load(DATA_DIR / "vectors.jsonl")
    engine = AnalysisEngine(DATA_DIR, embedder, vector_store, settings, llm=_llm_client(settings))
    engine.build_report(path=DATA_DIR / "report.md")


with DAG(
    dag_id="ie_pipeline",
    default_args=DEFAULT_ARGS,
    description="Veille d'intelligence économique : collecte -> index -> digest",
    schedule_interval="0 6 * * *",  # tous les jours à 06:00
    catchup=False,
    tags=["intelligence-economique", "nlp"],
) as dag:
    ingest = PythonOperator(task_id="ingest_and_index", python_callable=_ingest)
    report = PythonOperator(task_id="digest", python_callable=_report)

    ingest >> report
