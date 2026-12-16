"""Tests du store vectoriel (ajout, recherche, persistance)."""

from __future__ import annotations

import numpy as np

from ie.index.store import VectorRecord, VectorStore


def _records():
    return [
        VectorRecord(doc_id="a", vector=np.array([1.0, 0.0]), payload={"title": "A", "source": "s1"}),
        VectorRecord(doc_id="b", vector=np.array([0.0, 1.0]), payload={"title": "B", "source": "s2"}),
        VectorRecord(doc_id="c", vector=np.array([0.7, 0.7]), payload={"title": "C", "source": "s1"}),
    ]


def test_add_and_search():
    store = VectorStore()
    assert store.add(_records()) == 3
    assert len(store) == 3
    hits = store.search(np.array([0.9, 0.1]), k=2)
    assert len(hits) == 2
    assert hits[0][1]["title"] == "A"
    assert hits[1][1]["title"] in ("C", "B")
    assert hits[0][0] >= hits[1][0]


def test_add_idempotent_on_doc_id():
    store = VectorStore()
    store.add(_records())
    store.add([VectorRecord(doc_id="a", vector=np.array([0.9, 0.1]), payload={"title": "A2", "source": "s1"})])
    assert len(store) == 3
    hits = store.search(np.array([1.0, 0.0]), k=1)
    assert hits[0][1]["title"] == "A2"  # le vecteur a été remplacé


def test_search_filter_source():
    store = VectorStore()
    store.add(_records())
    hits = store.search(np.array([0.1, 0.9]), k=5, filter_source="s2")
    assert len(hits) == 1
    assert hits[0][1]["title"] == "B"


def test_search_empty_store():
    assert VectorStore().search(np.array([1.0, 0.0]), k=3) == []


def test_save_load_roundtrip(tmp_path):
    store = VectorStore()
    store.add(_records())
    path = tmp_path / "vectors.jsonl"
    store.save(path)
    loaded = VectorStore.load(path)
    assert len(loaded) == 3
    hits_orig = store.search(np.array([1.0, 0.0]), k=3)
    hits_loaded = loaded.search(np.array([1.0, 0.0]), k=3)
    assert [h[1]["title"] for h in hits_orig] == [h[1]["title"] for h in hits_loaded]
    assert np.allclose(np.array([h[0] for h in hits_orig]), np.array([h[0] for h in hits_loaded]))


def test_load_missing_file(tmp_path):
    loaded = VectorStore.load(tmp_path / "inexistant.jsonl")
    assert len(loaded) == 0
