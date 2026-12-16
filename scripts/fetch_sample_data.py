"""Génère les snapshots hors ligne dans ``sample_data/``.

Récupère les vraies données (API data.gouv.fr + flux RSS France 24) et les
enregistre pour permettre une démonstration 100% offline :

    python scripts/fetch_sample_data.py

Puis :

    python -m ie.cli ingest --offline
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ie.connectors import get_default_rss_sources  # noqa: E402

SAMPLE_DIR = PROJECT_ROOT / "sample_data"


def main() -> int:
    import requests

    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    failures = 0

    # 1) data.gouv.fr
    try:
        resp = requests.get(
            "https://www.data.gouv.fr/api/1/datasets/",
            params={"q": "économie", "page_size": 20, "order_by": "-last_update"},
            timeout=20,
            headers={"User-Agent": "ie-platform/0.1 (contact: vous@exemple.fr)"},
        )
        resp.raise_for_status()
        (SAMPLE_DIR / "datagouv_economie.json").write_text(
            json.dumps(resp.json(), ensure_ascii=False, indent=1), encoding="utf-8"
        )
        data = resp.json().get("data", [])
        print(f"[ok] data.gouv.fr : {len(data)} jeux de données -> datagouv_economie.json")
    except Exception as exc:  # noqa: BLE001
        failures += 1
        print(f"[FAIL] data.gouv.fr : {exc}")

    # 2) flux RSS
    for source_name, source_url in get_default_rss_sources():
        try:
            resp = requests.get(
                source_url, timeout=20, headers={"User-Agent": "ie-platform/0.1 (contact: vous@exemple.fr)"}
            )
            resp.raise_for_status()
            target = SAMPLE_DIR / f"rss_{source_name}.xml"
            target.write_bytes(resp.content)
            n_items = resp.content.count(b"<item>") or resp.content.count(b"<entry>")
            print(f"[ok] RSS {source_name} : ~{n_items} items -> {target.name}")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"[FAIL] RSS {source_name} : {exc}")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
