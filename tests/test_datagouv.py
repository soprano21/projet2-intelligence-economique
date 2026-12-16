"""Tests du connecteur data.gouv.fr (hors ligne, sur un payload fixture)."""

from __future__ import annotations

from ie.connectors.datagouv import DatagouvConnector

SAMPLE_PAYLOAD = {
    "total": 2,
    "data": [
        {
            "id": "d1",
            "title": "Indicateurs économiques régionaux",
            "description": "PIB, emploi et inflation par région, 2015-2025.",
            "page": "https://www.data.gouv.fr/datasets/d1",
            "last_update": "2026-12-01T09:00:00",
            "tags": ["economie", "regions"],
        },
        {
            "id": "d2",
            "title": "Sans description",
            "description": None,
            "page": "https://www.data.gouv.fr/datasets/d2",
            "last_update": None,
            "tags": None,
        },
    ],
}


def test_parse_datasets():
    docs = DatagouvConnector().parse(SAMPLE_PAYLOAD, "économie")
    assert len(docs) == 2
    assert docs[0].source == "data.gouv.fr"
    assert docs[0].title == "Indicateurs économiques régionaux"
    assert docs[0].url == "https://www.data.gouv.fr/datasets/d1"
    assert docs[0].published_at == "2026-12-01T09:00:00"
    assert "economie" in docs[0].tags
    assert docs[1].title == "Sans description"
    assert docs[1].body == ""
    assert docs[1].tags == ["jeu-de-donnees"]


def test_parse_datasets_skips_empty_titles():
    payload = {"data": [{"id": "x", "title": "   ", "description": "d"}]}
    assert DatagouvConnector().parse(payload, "x") == []


def test_parse_datasets_respects_page_size():
    payload = {
        "data": [
            {"id": str(i), "title": f"t{i}", "description": "d", "page": f"u{i}", "last_update": None}
            for i in range(10)
        ]
    }
    docs = DatagouvConnector(page_size=3).parse(payload, "x")
    assert len(docs) == 3


def test_parse_empty_payload():
    assert DatagouvConnector().parse({}, "x") == []
