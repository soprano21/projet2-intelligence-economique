FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ie/ ie/
COPY scripts/ scripts/
COPY sample_data/ sample_data/
COPY pyproject.toml .

ENV IE_DATA_DIR=/app/data
VOLUME ["/app/data"]

# Par défaut : pipeline complet hors ligne (snapshots fournis).
# Pour la collecte live : docker compose run ie python -m ie.cli ingest
CMD ["python", "-m", "ie.cli", "ingest", "--offline"]
