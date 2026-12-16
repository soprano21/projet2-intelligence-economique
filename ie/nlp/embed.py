"""Interface d'encodage de texte en vecteur (embeddings).

Deux implémentations fournies :
- ``TfIdfLsaEmbedder`` : déterministe, hors ligne, sans clé d'API.
  Sert aussi de *fallback* fiable en production.
- ``OpenAiCompatibleEmbedder`` : appels à un endpoint ``/embeddings``
  compatible OpenAI (OpenAI, Ollama, vLLM, Azure OpenAI, ...).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from .text import content_words


class Embedder(ABC):
    """Interface : texte -> vecteur."""

    dim: int | None = None

    @abstractmethod
    def encode(self, texts: list[str]) -> np.ndarray:
        """Encode une liste de textes. Retourne (len(texts), dim)."""
        raise NotImplementedError

    def encode_one(self, text: str) -> np.ndarray:
        return self.encode([text])[0]


class TfIdfLsaEmbedder(Embedder):
    """TF-IDF (n-grammes 1-2) + LSA (TruncatedSVD). Déterministe."""

    def __init__(self, n_components: int = 128, max_features: int = 20000) -> None:
        self.n_components = n_components
        self.max_features = max_features
        self._vectorizer = None
        self._svd = None
        self.dim = n_components

    def fit(self, documents: list[str]) -> "TfIdfLsaEmbedder":
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer

        joined = [" ".join(content_words(d)) for d in documents]
        if not any(joined):
            joined = [""]
        self._vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            max_features=self.max_features,
            min_df=1,
            sublinear_tf=True,
        )
        matrix = self._vectorizer.fit_transform(joined)
        n_components = max(1, min(self.n_components, matrix.shape[0] - 1, matrix.shape[1] - 1))
        self._svd = TruncatedSVD(n_components=n_components, random_state=42)
        self._svd.fit(matrix)
        self.dim = n_components
        return self

    def encode(self, texts: list[str]) -> np.ndarray:
        if self._vectorizer is None:
            raise RuntimeError("TfIdfLsaEmbedder doit être fit() avant encode().")
        joined = [" ".join(content_words(t)) for t in texts]
        matrix = self._vectorizer.transform(joined)
        vectors = self._svd.transform(matrix)
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return vectors / norms

    @property
    def feature_names(self) -> list[str]:
        if self._vectorizer is None:
            return []
        return list(self._vectorizer.get_feature_names_out())

    def top_terms(self, text: str, k: int = 8) -> list[str]:
        """Termes TF-IDF dominants d'un texte (utilisé pour le résumé/analyse)."""
        if self._vectorizer is None:
            return content_words(text)[:k]
        vec = self._vectorizer.transform([" ".join(content_words(text))]).toarray().ravel()
        order = np.argsort(vec)[::-1][:k]
        names = self._vectorizer.get_feature_names_out()
        return [str(names[i]) for i in order if vec[i] > 0][:k]

    def topic_terms(self, n_topics: int = 4, n_terms: int = 5) -> list[list[str]]:
        """Termes caractéristiques des axes LSA (thèmes du corpus)."""
        if self._svd is None or self._vectorizer is None:
            return []
        names = self._vectorizer.get_feature_names_out()
        topics: list[list[str]] = []
        for comp in self._svd.components_[:n_topics]:
            order = np.argsort(np.abs(comp))[::-1][:n_terms]
            topics.append([str(names[i]) for i in order])
        return topics


class OpenAiCompatibleEmbedder(Embedder):
    """Embeddings via un endpoint ``POST {base_url}/embeddings`` compatible OpenAI.

    Nécessite un modèle de dimension connue (``dim``).
    """

    def __init__(self, base_url: str, api_key: str, model: str, dim: int,
                 batch_size: int = 32, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.dim = dim
        self.batch_size = batch_size
        self.timeout = timeout

    def encode(self, texts: list[str]) -> np.ndarray:
        import requests

        out: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            resp = requests.post(
                f"{self.base_url}/embeddings",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model, "input": batch},
                timeout=self.timeout,
            )
            resp.raise_for_status()
            data = resp.json()["data"]
            data.sort(key=lambda d: d["index"])
            out.extend(d["embedding"] for d in data)
        vectors = np.asarray(out, dtype=np.float64)
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return vectors / norms
