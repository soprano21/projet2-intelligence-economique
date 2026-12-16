-- =============================================================
--  Option PRODUCTION : index vectoriel sur PostgreSQL + pgvector
-- =============================================================
--  Le projet fonctionne avec un index vectoriel numpy/JSONL
--  (zéro infra). Ce script montre la migration vers une base
--  vectorielle « série B » quand le volume le justifie :
--  recherche partagée entre apps, index HNSW, pas de
--  re-sérialisation du corpus.
--
--  Démo locale :
--    docker run -d --name ie-pg -e POSTGRES_PASSWORD=ie -p 5432:5432 \
--      pgvector/pgvector:pg16
--    psql -h localhost -U postgres -d postgres -f sql/pgvector.sql

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    doc_id       TEXT PRIMARY KEY,
    source       TEXT NOT NULL,
    title        TEXT NOT NULL,
    body         TEXT NOT NULL,
    url          TEXT NOT NULL DEFAULT '',
    published_at TIMESTAMPTZ,
    tags         TEXT[] NOT NULL DEFAULT '{}',
    embedding    vector(128)  -- taille = dim de vos embeddings (128 pour le LSA de la démo)
);

CREATE INDEX IF NOT EXISTS documents_source_idx ON documents (source);
CREATE INDEX IF NOT EXISTS documents_embedding_hnsw
    ON documents USING hnsw (embedding vector_cosine_ops);

-- Rechargement idempotent (upsert) :
-- INSERT INTO documents (doc_id, source, title, body, url, published_at, tags, embedding)
-- VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
-- ON CONFLICT (doc_id) DO UPDATE SET
--     title = excluded.title,
--     body = excluded.body,
--     published_at = excluded.published_at,
--     tags = excluded.tags,
--     embedding = excluded.embedding;

-- Recherche sémantique : 5 documents les plus proches.
-- (distance cosinus : 1 - score)
-- SELECT doc_id, title, source, url, published_at,
--        1 - (embedding <=> $query) AS score
-- FROM documents
-- ORDER BY embedding <=> $query
-- LIMIT 5;
