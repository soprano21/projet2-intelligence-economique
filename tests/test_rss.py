"""Tests du connecteur RSS (hors ligne, sur un flux fixture)."""

from __future__ import annotations

from ie.connectors.rss import RssConnector, extract_domain, strip_html

SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Flux de test</title>
    <item>
      <title>Article un : l'IA en économie</title>
      <link>https://www.example.fr/1</link>
      <description><![CDATA[<p>Le corps de l'article <b>avec HTML</b>.</p>]]></description>
      <guid>g1</guid>
      <pubDate>Mon, 14 Dec 2026 10:00:00 GMT</pubDate>
      <category>Économie</category>
    </item>
    <item>
      <title>Article deux</title>
      <link>https://www.example.fr/2</link>
      <description></description>
      <guid>g2</guid>
      <pubDate>date-invalide</pubDate>
    </item>
    <item>
      <title></title>
      <link>https://www.example.fr/3</link>
      <description>sans titre : doit être ignoré</description>
    </item>
  </channel>
</rss>
"""


def test_strip_html():
    assert strip_html("<p>Bonjour <b>le</b> monde</p>") == "Bonjour le monde"
    assert strip_html("A &amp; B") == "A & B"


def test_extract_domain():
    assert extract_domain("https://www.example.fr/page") == "example.fr"
    assert extract_domain("https://example.fr") == "example.fr"
    assert extract_domain("pas-une-url") == ""


def test_parse_feed():
    connector = RssConnector(source_url="https://www.example.fr/rss", source_name="test")
    docs = connector.parse(SAMPLE_RSS.encode("utf-8"), "test")
    assert len(docs) == 2  # le 3e item (sans titre) est ignoré
    assert docs[0].title == "Article un : l'IA en économie"
    assert docs[0].source == "test"
    assert docs[0].published_at.startswith("2026-12-14")
    assert "<b>" not in docs[0].body
    assert "avec HTML" in docs[0].body
    assert docs[1].published_at is None  # date invalide -> None
    assert docs[0].doc_id != docs[1].doc_id


def test_parse_feed_max_items():
    connector = RssConnector(source_url="https://www.example.fr/rss", max_items=1)
    docs = connector.parse(SAMPLE_RSS.encode("utf-8"), "test")
    assert len(docs) == 1
