-- Schéma E-Matching (PostgreSQL 16 + pgvector).
-- Dimension des vecteurs : 1024 (Qwen3-0.6B). Pour e5-small, remplacer par 384.

BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;

-- Comptes : seule donnée d'identité stockée (e-mail). Aucun nom, âge, genre ni photo.
CREATE TABLE IF NOT EXISTS users (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL
                  CHECK (role IN ('candidate', 'recruiter', 'admin', 'counselor')),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Référentiel de compétences (ESCO).
CREATE TABLE IF NOT EXISTS skills (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    esco_uri   TEXT NOT NULL UNIQUE,
    label      TEXT NOT NULL,
    skill_type TEXT
);

CREATE TABLE IF NOT EXISTS skill_synonyms (
    id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    skill_id BIGINT NOT NULL REFERENCES skills (id) ON DELETE CASCADE,
    synonym  TEXT NOT NULL,
    UNIQUE (skill_id, synonym)
);

-- Profils candidats (external_id = identifiant du dataset, ex. P0001).
CREATE TABLE IF NOT EXISTS candidate_profiles (
    id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_id      TEXT UNIQUE,
    user_id          BIGINT UNIQUE REFERENCES users (id) ON DELETE CASCADE,
    desired_job      TEXT,
    education_level  TEXT CHECK (education_level IN ('Bac', 'Bac+2', 'Bac+3', 'Bac+5')),
    years_experience DOUBLE PRECISION CHECK (years_experience >= 0),
    city             TEXT,
    languages        TEXT[] NOT NULL DEFAULT '{}',
    skills           TEXT[] NOT NULL DEFAULT '{}',
    cv_text          TEXT,
    synthetic        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Compétences d'un profil, avec la méthode d'extraction et le texte d'origine
-- (le candidat peut corriger : method = 'manuel').
CREATE TABLE IF NOT EXISTS profile_skills (
    profile_id  BIGINT NOT NULL REFERENCES candidate_profiles (id) ON DELETE CASCADE,
    skill_id    BIGINT NOT NULL REFERENCES skills (id),
    method      TEXT NOT NULL DEFAULT 'exact',
    source_text TEXT,
    PRIMARY KEY (profile_id, skill_id)
);

-- Offres d'emploi.
CREATE TABLE IF NOT EXISTS job_offers (
    id                   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_id          TEXT UNIQUE,
    recruiter_id         BIGINT REFERENCES users (id) ON DELETE SET NULL,
    title                TEXT NOT NULL,
    target_job           TEXT,
    sector               TEXT,
    city                 TEXT,
    contract_type        TEXT CHECK (contract_type IN ('CDI', 'CDD', 'Stage', 'Intérim')),
    education_level      TEXT CHECK (education_level IN ('Bac', 'Bac+2', 'Bac+3', 'Bac+5')),
    min_experience_years INTEGER NOT NULL DEFAULT 0 CHECK (min_experience_years >= 0),
    required_skills      TEXT[] NOT NULL DEFAULT '{}',
    nice_to_have_skills  TEXT[] NOT NULL DEFAULT '{}',
    description          TEXT,
    status               TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    synthetic            BOOLEAN NOT NULL DEFAULT TRUE,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS offer_skills (
    offer_id    BIGINT NOT NULL REFERENCES job_offers (id) ON DELETE CASCADE,
    skill_id    BIGINT NOT NULL REFERENCES skills (id),
    requirement TEXT NOT NULL CHECK (requirement IN ('required', 'nice_to_have')),
    PRIMARY KEY (offer_id, skill_id)
);

-- Vecteurs (pgvector), un par modèle d'embeddings.
CREATE TABLE IF NOT EXISTS profile_embeddings (
    profile_id BIGINT NOT NULL REFERENCES candidate_profiles (id) ON DELETE CASCADE,
    model      TEXT NOT NULL,
    embedding  vector(1024) NOT NULL,
    PRIMARY KEY (profile_id, model)
);
CREATE INDEX IF NOT EXISTS profile_embeddings_hnsw
    ON profile_embeddings USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS offer_embeddings (
    offer_id  BIGINT NOT NULL REFERENCES job_offers (id) ON DELETE CASCADE,
    model     TEXT NOT NULL,
    embedding vector(1024) NOT NULL,
    PRIMARY KEY (offer_id, model)
);
CREATE INDEX IF NOT EXISTS offer_embeddings_hnsw
    ON offer_embeddings USING hnsw (embedding vector_cosine_ops);

-- Résultats de matching (mêmes champs que MatchResult dans matching/base.py).
CREATE TABLE IF NOT EXISTS match_results (
    id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    profile_id     BIGINT NOT NULL REFERENCES candidate_profiles (id) ON DELETE CASCADE,
    offer_id       BIGINT NOT NULL REFERENCES job_offers (id) ON DELETE CASCADE,
    engine         TEXT NOT NULL,
    score          DOUBLE PRECISION NOT NULL CHECK (score BETWEEN 0 AND 1),
    parts          JSONB NOT NULL DEFAULT '{}',
    common_skills  TEXT[] NOT NULL DEFAULT '{}',
    missing_skills TEXT[] NOT NULL DEFAULT '{}',
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (profile_id, offer_id, engine)
);
CREATE INDEX IF NOT EXISTS match_results_by_profile
    ON match_results (profile_id, engine, score DESC);

-- Mesures de performance des moteurs (dashboard).
CREATE TABLE IF NOT EXISTS evaluation_runs (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    engine     TEXT NOT NULL,
    dataset    TEXT NOT NULL,
    metrics    JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Journal des accès (loi 09-08 : traçabilité).
CREATE TABLE IF NOT EXISTS audit_log (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    BIGINT REFERENCES users (id) ON DELETE SET NULL,
    action     TEXT NOT NULL,
    entity     TEXT,
    entity_id  TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMIT;
