"""Tests des utilitaires NLP (hors ligne, déterministes)."""

from __future__ import annotations

from ie.nlp.text import clean_text, content_words, stem, tokenize


def test_normalize_lowercases_and_strips():
    assert clean_text("  Bonjour   le MONDE ") == "bonjour le monde"


def test_tokenize_filters_stopwords():
    tokens = tokenize("Le gouvernement a annoncé une réforme fiscale")
    assert "le" not in tokens
    assert "a" not in tokens
    assert "une" not in tokens
    assert "reforme" in tokens  # accents repliés, stopwords retirés
    assert "fiscale" in tokens


def test_tokenize_handles_accents():
    assert "donnees" in tokenize("Les données économiques")
    assert "economie" in tokenize("l'économie de la donnée")


def test_tokenizer_rejects_short_tokens():
    assert tokenize("a et ou la") == []


def test_stem_deterministic():
    assert stem("données") == stem("données")
    assert stem("données") == "donn"
    assert len(stem("données")) < len("données")


def test_content_words_order_preserved():
    words = content_words("inflation inflation croissance")
    assert len(words) == 3
    assert words[0] == words[1]  # le même mot -> même forme stemmée


def test_clean_text_single_line():
    assert "\n" not in clean_text("ligne1\nligne2\ttab")
