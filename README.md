# Plateforme d'Intelligence Économique — NLP · Index vectoriel · LLM

Pipeline de veille qui surveille des **sources publiques** (flux RSS + API
data.gouv.fr), les **nettoie**, les **encode** (TF-IDF + LSA, ou embeddings
LLM), les indexe dans un **store vectoriel** (recherche par similarité de
cosinus) et produit **synthèses et digests** — avec LLM si configuré, sinon
avec une **dégradation gracieuse hors ligne** (résumé extractif déterministe).

> **Cas d'usage** : intelligence économique / veille stratégique — le même
> type de plateforme qu'une SATT ou une DSI déploierait pour orienter ses
> choix produit et ses arbitrages métier à partir de données publiques.

## Ce que fait le pipeline

```mermaid
flowchart LR
    A["RSS<br/>(France 24)"] -->|RssConnector| C[(documents.db<br/>SQLite raw)]
    B["API data.gouv.fr"] -->|DatagouvConnector| C
    C --> E["NLP<br/>nettoyage + TF-IDF/LSA"]
    E --> V[(vectors.jsonl<br/>index vectoriel)]
    V --> S["Recherche sémantique<br/>top-k cosinus"]
    S --> R["Synthèse<br/>LLM (optionnel) / extractive"]
    E --> D["Digest Markdown<br/>thèmes LSA + KPI"]
    AF["Airflow (optionnel)<br/>dags/ie_pipeline.py"] -.->|orchestre| C
```

| Brique | Rôle |
|---|---|
| Connecteurs | Une classe par source (RSS, API JSON) — ajouter une source = un connecteur |
| SQLite raw | Zone brute idempotente (upsert par doc_id) |
| NLP | Tokenisation FR (élisions, accents), stopwords, stemming léger, TF-IDF + LSA |
| Store vectoriel | Top-k par cosinus (numpy), persistance JSONL, filtre par source |
| LLM optionnel | API compatible OpenAI (chat + embeddings) ; **hors ligne = extractif déterministe** |
| Digest | Thèmes LSA + documents clés + KPI de fraîcheur (Markdown) |
| Airflow (optionnel) | DAG `ie_pipeline.py` pour la planification en production |

## Démarrage rapide

```bash
python -m venv .venv && .venv\Scripts\activate   # Windows (Linux : source .venv/bin/activate)
pip install -r requirements.txt -r requirements-dev.txt

python -m ie.cli ingest          # collecte live (API + RSS) -> SQLite -> index
python -m ie.cli search "inflation croissance" -k 5
python -m ie.cli report          # digest -> data/report.md
python -m ie.cli stats
```

**Hors ligne** (sans réseau, snapshots fournis dans `sample_data/`) :

```bash
python -m ie.cli ingest --offline
```

**Avec LLM** (optionnel) : `cp .env.example .env` puis renseigner
`IE_LLM_BASE_URL` / `IE_LLM_API_KEY` / `IE_LLM_MODEL` (OpenAI, Ollama local,
vLLM...). Sans LLM, les synthèses sont extractives : le service reste
fonctionnel et testable.

**Docker** : `make up` (pipeline complet : ingest → report → stats).

## Tests & CI

- 38 tests unitaires/intégration **100% hors ligne** (fixtures incluses,
  aucun appel réseau, aucun LLM) : `make test`
- Lint : `make lint` (ruff)
- CI GitHub Actions : `ruff check` + `pytest` + run e2e offline
  (`.github/workflows/ci.yml`)

## Ajouter une source

1. `ie/connectors/` : nouvelle classe `Connector` (`.fetch()` -> `list[Document]`)
   ou réutiliser `RssConnector(url)`.
2. L'ajouter dans `ie/cli.py` (`_build_connectors()`) ou via le DAG.

Une source en panne n'arrête pas le pipeline : chaque connecteur est isolé
dans un try/except et l'erreur est tracée dans le `PipelineReport`.

## Choix d'architecture (à savoir présenter)

- **Dégradation gracieuse** : sans LLM (ni clé, ni réseau), la synthèse
  bascule sur un résumé extractif déterministe → le service est toujours
  disponible, les tests ne dépendent d'aucune API payante.
- **Connecteurs isolés** : l'erreur d'une source ne bloque pas les autres ;
  le rapport d'exécution liste les erreurs non bloquantes.
- **Raw zone idempotente** : upsert par doc_id (hash de l'URL) → re-exécuter
  le pipeline ne duplique rien.
- **Index vectoriel simple (numpy/JSONL)** : zéro infrastructure, lisible,
  testable ; `sql/pgvector.sql` documente la migration production
  (PostgreSQL + pgvector, index HNSW) quand le volume le justifie.
- **Embeddings pluggables** : `TfIdfLsaEmbedder` (démo, hors ligne) et
  `OpenAiCompatibleEmbedder` (production) partagent la même interface.
- **Rechargement de requête hors vocabulaire** : si la requête n'a aucun
  terme dans le corpus, le service renvoie les documents les plus récents
  (cas limite géré, message explicite) au lieu d'un résultat vide opaque.

## Limitations connues (honnêtes)

- Corpus démo : 2 sources, ~40 documents. En production : plus de sources,
  pagination, et index vectoriel partagé (pgvector/Qdrant).
- LSA sur TF-IDF = sémantique « termes », pas « intentions » ; les
  embeddings LLM (`OpenAiCompatibleEmbedder`) améliorent la qualité.
- Pas de dédoublonnage sémantique (2 articles du même événement restent
  distincts) ; un clustering de similarité serait la suite logique.
- Le DAG Airflow n'est pas exécuté en CI (besoin d'un cluster) : le pipeline
  est identique, lancé par la CLI.

## Licence

MIT — voir `LICENSE`.
