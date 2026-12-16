"""Tests du stockage SQLite des documents (idempotence, compteurs)."""

from __future__ import annotations

from ie.models import Document
from ie.storage import DocumentStore


def _doc(i: int, title: str = "t") -> Document:
    return Document(source="s", title=title, body="b", url=f"https://ex.fr/{i}")


def test_upsert_idempotent(tmp_path):
    store = DocumentStore(tmp_path / "t.db")
    store.upsert([_doc(1), _doc(2)])
    store.upsert([_doc(1, title="t2"), _doc(2)])  # re-ingestion
    docs = store.fetch_all()
    assert len(docs) == 2
    by_id = {d.doc_id: d for d in docs}
    assert by_id[_doc(1).doc_id].title == "t2"
    store.close()


def test_counts_by_source(tmp_path):
    store = DocumentStore(tmp_path / "t.db")
    store.upsert([_doc(1), _doc(2)])
    store.upsert([Document(source="autre", title="x", body="y", url="https://ex.fr/3")])
    counts = store.counts_by_source()
    assert counts == {"autre": 1, "s": 2}
    store.close()


def test_fetch_all_roundtrip(tmp_path):
    store = DocumentStore(tmp_path / "t.db")
    doc = Document(
        source="s",
        title="Titre",
        body="Corps",
        url="https://ex.fr/1",
        published_at="2026-12-14T10:00:00",
        tags=["a", "b"],
    )
    store.upsert([doc])
    loaded = store.fetch_all()
    assert len(loaded) == 1
    assert loaded[0].title == "Titre"
    assert loaded[0].published_at == "2026-12-14T10:00:00"
    assert loaded[0].tags == ["a", "b"]
    assert loaded[0].doc_id == doc.doc_id
    store.close()


def test_doc_id_stable():
    assert _doc(1).doc_id == _doc(1).doc_id
    assert _doc(1).doc_id != _doc(2).doc_id
