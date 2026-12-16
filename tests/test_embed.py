"""Tests de l'encodage TF-IDF + LSA (hors ligne)."""

from __future__ import annotations

import numpy as np

from ie.nlp.embed import TfIdfLsaEmbedder

DOCS = [
    "l'intelligence artificielle et les modèles de langage transforment l'économie",
    "le prix du pétrole et les marchés financiers en forte hausse",
    "un nouveau modèle de langage ouvre l'ère de l'intelligence artificielle générative",
    "baisse des taux directeurs et perspectives macroéconomiques",
    "la recherche vectorielle améliore la recherche d'information",
]


def _fitted() -> TfIdfLsaEmbedder:
    embedder = TfIdfLsaEmbedder(n_components=8, max_features=5000)
    embedder.fit(DOCS)
    return embedder


def test_encode_shape_and_norm():
    embedder = _fitted()
    vectors = embedder.encode(DOCS)
    assert vectors.shape == (len(DOCS), embedder.dim)
    norms = np.linalg.norm(vectors, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-6)


def test_encode_one_matches_encode():
    embedder = _fitted()
    assert np.allclose(embedder.encode_one(DOCS[0]), embedder.encode(DOCS)[0])


def test_similar_documents_close():
    embedder = _fitted()
    vectors = embedder.encode(DOCS)
    sim_ac = float(vectors[0] @ vectors[2])  # IA / modèles de langage
    sim_ab = float(vectors[0] @ vectors[1])  # IA / pétrole
    assert sim_ac > sim_ab


def test_top_terms():
    embedder = _fitted()
    terms = embedder.top_terms("intelligence artificielle modèle de langage", k=5)
    assert terms
    assert any("intelligence" in t or "langage" in t for t in terms)


def test_topic_terms():
    embedder = _fitted()
    topics = embedder.topic_terms(n_topics=3, n_terms=4)
    assert len(topics) == 3
    assert all(len(t) <= 4 for t in topics)


def test_encode_before_fit_raises():
    embedder = TfIdfLsaEmbedder()
    try:
        embedder.encode(["x"])
        raise AssertionError("doit lever RuntimeError")
    except RuntimeError:
        pass
