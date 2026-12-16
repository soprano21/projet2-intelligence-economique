"""Configuration de la plateforme (variables d'environnement + .env local)."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Charge .env à la racine du projet (sans écraser l'existant)."""
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv()


class Settings:
    """Paramètres de la plateforme, lus depuis l'environnement."""

    def __init__(self) -> None:
        self.offline: bool = os.environ.get("IE_OFFLINE", "false").lower() == "true"
        data_dir = Path(os.environ.get("IE_DATA_DIR", "data"))
        self.data_dir: Path = data_dir if data_dir.is_absolute() else PROJECT_ROOT / data_dir
        self.max_items_per_source: int = int(os.environ.get("IE_MAX_ITEMS_PER_SOURCE", "30"))
        self.llm_base_url: str = os.environ.get("IE_LLM_BASE_URL", "")
        self.llm_api_key: str = os.environ.get("IE_LLM_API_KEY", "")
        self.llm_model: str = os.environ.get("IE_LLM_MODEL", "")

    @property
    def llm_configured(self) -> bool:
        """True si un LLM (API compatible OpenAI) est paramétré."""
        return bool(self.llm_base_url and self.llm_api_key and self.llm_model)


def get_settings() -> Settings:
    """Fabrique des Settings courantes."""
    return Settings()
