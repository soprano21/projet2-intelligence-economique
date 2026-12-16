"""Client LLM minimal (endpoint ``/chat/completions`` compatible OpenAI).

Supporte OpenAI, Ollama (``/v1``), vLLM, Azure OpenAI, etc.
Sans clé d'API, la plateforme bascule sur un résumé extractif déterministe.
"""

from __future__ import annotations


class LlmClient:
    """Client de chat LLM (un seul appel synchrone, retry simple)."""

    def __init__(self, base_url: str, api_key: str, model: str,
                 timeout: float = 60.0, max_retries: int = 2, temperature: float = 0.3) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self.temperature = temperature

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """Appel chat simple. Lève ``RuntimeError`` si impossible après retries."""
        import requests

        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        last_error: Exception | None = None
        for _ in range(self.max_retries + 1):
            try:
                resp = requests.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=self.timeout,
                )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"].strip()
            except Exception as exc:  # noqa: BLE001 - retry générique
                last_error = exc
        raise RuntimeError(f"Échec LLM après {self.max_retries + 1} tentatives: {last_error}")


class ExtractiveSummarizer:
    """Fallback hors ligne : résumé extractif (phrases les plus représentatives).

    Déterministe, sans modèle. Utilisé quand aucun LLM n'est configuré,
    et sert de garde-fou en production (le digest reste toujours produit).
    """

    def __init__(self, max_sentences: int = 3) -> None:
        self.max_sentences = max_sentences

    def summarize(self, text: str, top_terms: list[str] | None = None) -> str:
        from ..nlp.text import clean_text, content_words

        text = clean_text(text)
        if not text:
            return ""
        sentences = [s.strip() for s in _split_sentences(text) if len(s.strip()) >= 25]
        if not sentences:
            return text[:300]
        if len(sentences) <= self.max_sentences:
            return " ".join(sentences)
        terms = set(top_terms or content_words(text))
        scored = []
        for i, s in enumerate(sentences):
            words = content_words(s)
            score = sum(1 for w in words if w in terms) / max(len(words), 1)
            score += 0.05 * len(words) / max(len(sentences), 1)  # léger bonus longueur
            scored.append((score, i, s))
        scored.sort(key=lambda t: (-t[0], t[1]))
        best = sorted(scored[: self.max_sentences], key=lambda t: t[1])
        return " ".join(s for _, _, s in best)


def _split_sentences(text: str) -> list[str]:
    import re

    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ0-9])", text)
    return [p.strip() for p in parts if p.strip()]
