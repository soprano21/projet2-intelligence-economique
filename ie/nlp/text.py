"""Prétraitement de texte : nettoyage, tokenisation, stopwords FR/EN."""

from __future__ import annotations

import re
import unicodedata

_TOKEN_RE = re.compile(r"[a-zàâäéèêëîïôöùûüç]+[\w'-]*")
_WS_RE = re.compile(r"\s+")

# Stopwords courtes FR + EN (suffisantes pour une veille d'actualité).
STOPWORDS = frozenset(
    ["a", "an", "and", "au", "aux", "ces", "cette", "cet", "ces", "ce", "chez", "donc", "du", "d", "d'un", "de", "des", "en", "et", "eu", "eux", "il", "ils", "je", "la", "le", "les", "leur", "leurs", "l", "ma", "mais", "me", "mes", "moi", "mon", "ne", "nos", "nous", "on", "ou", "par", "pour", "qui", "se", "ses", "son", "sur", "the", "to", "of", "and", "in", "on", "at", "is", "are", "was", "were", "be", "been", "with", "for", "it", "its", "this", "that", "these", "those", "from", "as", "by", "or", "nor", "not", "but", "if", "then", "else", "when", "while", "un", "une", "vous", "vous", "nous", "nous", "ils", "elles", "elles", "elle", "il", "il", "nous", "vous", "ils", "elles", "aussi", "ainsi", "afin", "après", "avant", "sans", "sous", "vers", "dans", "entre", "vers", "chez", "contre", "durant", "l'", "le", "la", "les"]
)


def normalize(text: str) -> str:
    """NFC, minuscules, suppression des accents optionnels gérés séparément."""
    if not text:
        return ""
    return unicodedata.normalize("NFC", text).strip().lower()


def accent_fold(text: str) -> str:
    """Repli des accents pour le stemming léger (é -> e)."""
    nfkd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def tokenize(text: str) -> list[str]:
    """Tokenise un texte (mot > 1 caractère, hors stopwords).

    Gère les élisions françaises : ``l'économie`` -> ``economie``.
    """
    text = normalize(text)
    tokens: list[str] = []
    for raw in _TOKEN_RE.findall(text):
        parts = [p for p in raw.split("'") if p]
        kept = [p for p in parts if len(p) >= 2] or parts
        if not kept:
            continue
        token = accent_fold(kept[-1]).strip("-")
        if len(token) < 2:
            continue
        if token in STOPWORDS:
            continue
        tokens.append(token)
    return tokens


def stem(token: str) -> str:
    """Stemming ultra-léger (suffixes FR courants). Déterministe, testable."""
    if len(token) <= 4:
        return token
    for suffix in ("ations", "ation", "ements", "ement", "eaux", "aux", "eux",
                   "ment", "ités", "ité", "és", "ées", "er", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            return token[: -len(suffix)]
    return token


def content_words(text: str) -> list[str]:
    """Mots porteurs (tokenisés + stemmés), dans l'ordre, sans dédoublonnage."""
    return [stem(t) for t in tokenize(text)]


def clean_text(text: str) -> str:
    """Texte normalisé en une ligne (pour affichage / stockage)."""
    return _WS_RE.sub(" ", normalize(text)).strip()
