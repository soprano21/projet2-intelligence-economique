# À activer avant make :  .venv\Scripts\activate (Windows) ou source .venv/bin/activate
PYTHON ?= python

.PHONY: venv install lint test ingest ingest-offline index search report stats sample up down clean

venv:
	python -m venv .venv
	$(PYTHON) -m pip install -q --upgrade pip

install: venv
	$(PYTHON) -m pip install -q -r requirements.txt -r requirements-dev.txt

lint:
	$(PYTHON) -m ruff check .

test:
	$(PYTHON) -m pytest

# Collecte live (API data.gouv.fr + RSS), stockage et index
ingest:
	$(PYTHON) -m ie.cli ingest

# Collecte hors ligne depuis sample_data/ (sans réseau)
ingest-offline:
	$(PYTHON) -m ie.cli ingest --offline

# Recalcule les embeddings / l'index
index:
	$(PYTHON) -m ie.cli index

# Recherche sémantique : make search Q="intelligence artificielle" [-k 5]
search:
	$(PYTHON) -m ie.cli search "$(Q)" $(K)

# Digest Markdown (data/report.md)
report:
	$(PYTHON) -m ie.cli report

# Compteurs par source
stats:
	$(PYTHON) -m ie.cli stats

# Régénère les snapshots hors ligne (sample_data/) depuis les sources live
sample:
	$(PYTHON) scripts/fetch_sample_data.py

# Docker
up:
	docker compose up --build

down:
	docker compose down

clean:
	rm -rf data .pytest_cache .ruff_cache
