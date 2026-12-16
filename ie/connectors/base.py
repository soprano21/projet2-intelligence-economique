"""Connecteurs de sources de données (une classe par source)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import Document


class Connector(ABC):
    """Interface commune à tous les connecteurs de sources."""

    #: nom stable de la source (clé de tri, filtrage, KPI)
    name: str = "base"

    @abstractmethod
    def fetch(self) -> list[Document]:
        """Récupère les documents récents depuis la source.

        Doit être idempotent : deux appels consécutifs ne doivent pas
        dupliquer les documents (l'identifiant est stable, basé sur l'URL).
        """
        raise NotImplementedError
