"""Package de connecteurs de sources de données."""

from __future__ import annotations

from .base import Connector
from .datagouv import DatagouvConnector
from .rss import RssConnector, get_default_rss_sources

__all__ = ["Connector", "DatagouvConnector", "RssConnector", "get_default_rss_sources"]
