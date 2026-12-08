\set ON_ERROR_STOP on

BEGIN;

DO $$
DECLARE
    missing_tables TEXT[];
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector') THEN
        RAISE EXCEPTION 'extension vector absente';
    END IF;

    SELECT array_agg(table_name)
      INTO missing_tables
      FROM unnest(ARRAY[
          'users',
          'skills',
          'skill_synonyms',
          'candidate_profiles',
          'profile_skills',
          'job_offers',
          'offer_skills',
          'profile_embeddings',
          'offer_embeddings',
          'match_results',
          'evaluation_runs',
          'audit_log'
      ]) AS expected(table_name)
     WHERE to_regclass('public.' || table_name) IS NULL;

    IF missing_tables IS NOT NULL THEN
        RAISE EXCEPTION 'tables absentes : %', missing_tables;
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
          FROM information_schema.columns
         WHERE table_schema = 'public'
           AND table_name = 'candidate_profiles'
           AND column_name = 'skills'
           AND data_type = 'ARRAY'
    ) THEN
        RAISE EXCEPTION 'candidate_profiles.skills absent ou incorrect';
    END IF;

    IF NOT EXISTS (
        SELECT 1
          FROM information_schema.columns
         WHERE table_schema = 'public'
           AND table_name = 'candidate_profiles'
           AND column_name = 'years_experience'
           AND data_type = 'double precision'
           AND is_nullable = 'YES'
    ) THEN
        RAISE EXCEPTION 'candidate_profiles.years_experience absent ou incorrect';
    END IF;

    IF 2 <> (
        SELECT count(*)
          FROM information_schema.columns
         WHERE table_schema = 'public'
           AND table_name = 'job_offers'
           AND column_name IN ('required_skills', 'nice_to_have_skills')
           AND data_type = 'ARRAY'
    ) THEN
        RAISE EXCEPTION 'colonnes de compétences de job_offers absentes';
    END IF;
END
$$;

DO $$
DECLARE
    source_table TEXT;
    target_table TEXT;
    delete_action "char";
BEGIN
    FOR source_table, target_table, delete_action IN
        VALUES
            ('skill_synonyms', 'skills', 'c'::"char"),
            ('candidate_profiles', 'users', 'c'::"char"),
            ('profile_skills', 'candidate_profiles', 'c'::"char"),
            ('profile_skills', 'skills', 'a'::"char"),
            ('job_offers', 'users', 'n'::"char"),
            ('offer_skills', 'job_offers', 'c'::"char"),
            ('offer_skills', 'skills', 'a'::"char"),
            ('profile_embeddings', 'candidate_profiles', 'c'::"char"),
            ('offer_embeddings', 'job_offers', 'c'::"char"),
            ('match_results', 'candidate_profiles', 'c'::"char"),
            ('match_results', 'job_offers', 'c'::"char"),
            ('audit_log', 'users', 'n'::"char")
    LOOP
        IF NOT EXISTS (
            SELECT 1
              FROM pg_constraint
             WHERE contype = 'f'
               AND conrelid = source_table::regclass
               AND confrelid = target_table::regclass
               AND confdeltype = delete_action
        ) THEN
            RAISE EXCEPTION 'clé étrangère absente : % -> %',
                source_table, target_table;
        END IF;
    END LOOP;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
          FROM pg_indexes
         WHERE schemaname = 'public'
           AND indexname = 'profile_embeddings_hnsw'
           AND indexdef LIKE '%USING hnsw%vector_cosine_ops%'
    ) THEN
        RAISE EXCEPTION 'index HNSW des profils absent ou incorrect';
    END IF;

    IF NOT EXISTS (
        SELECT 1
          FROM pg_indexes
         WHERE schemaname = 'public'
           AND indexname = 'offer_embeddings_hnsw'
           AND indexdef LIKE '%USING hnsw%vector_cosine_ops%'
    ) THEN
        RAISE EXCEPTION 'index HNSW des offres absent ou incorrect';
    END IF;
END
$$;

DO $$
BEGIN
    BEGIN
        INSERT INTO users (email, password_hash, role)
        VALUES ('invalid-role@example.test', 'not-a-real-hash', 'invalid');
        RAISE EXCEPTION 'la contrainte users.role est absente';
    EXCEPTION
        WHEN check_violation THEN NULL;
    END;

    BEGIN
        INSERT INTO candidate_profiles (external_id, years_experience)
        VALUES ('DB-INVALID-EXPERIENCE', -1);
        RAISE EXCEPTION 'la contrainte years_experience est absente';
    EXCEPTION
        WHEN check_violation THEN NULL;
    END;

    BEGIN
        INSERT INTO job_offers (external_id, title, contract_type)
        VALUES ('DB-INVALID-CONTRACT', 'Contrôle', 'Freelance');
        RAISE EXCEPTION 'la contrainte contract_type est absente';
    EXCEPTION
        WHEN check_violation THEN NULL;
    END;
END
$$;

INSERT INTO candidate_profiles (external_id, years_experience, city)
VALUES ('DB-CHECK-PROFILE', 2, 'Fès')
ON CONFLICT (external_id) DO UPDATE
SET years_experience = EXCLUDED.years_experience,
    city = EXCLUDED.city;

INSERT INTO job_offers (external_id, title, contract_type)
VALUES ('DB-CHECK-OFFER', 'Offre de contrôle', 'CDI')
ON CONFLICT (external_id) DO UPDATE
SET title = EXCLUDED.title,
    contract_type = EXCLUDED.contract_type;

INSERT INTO profile_embeddings (profile_id, model, embedding)
SELECT id, 'qwen3-0.6b', array_fill(0::real, ARRAY[1024])::vector
  FROM candidate_profiles
 WHERE external_id = 'DB-CHECK-PROFILE'
ON CONFLICT (profile_id, model) DO UPDATE
SET embedding = EXCLUDED.embedding;

INSERT INTO offer_embeddings (offer_id, model, embedding)
SELECT id, 'qwen3-0.6b', array_fill(0::real, ARRAY[1024])::vector
  FROM job_offers
 WHERE external_id = 'DB-CHECK-OFFER'
ON CONFLICT (offer_id, model) DO UPDATE
SET embedding = EXCLUDED.embedding;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
          FROM profile_embeddings
         WHERE model = 'qwen3-0.6b'
           AND vector_dims(embedding) <> 1024
    ) THEN
        RAISE EXCEPTION 'dimension inattendue dans profile_embeddings';
    END IF;

    BEGIN
        INSERT INTO profile_embeddings (profile_id, model, embedding)
        SELECT id, 'wrong-dimension', '[1,2,3]'::vector
          FROM candidate_profiles
         WHERE external_id = 'DB-CHECK-PROFILE';
        RAISE EXCEPTION 'un vecteur de dimension incorrecte a été accepté';
    EXCEPTION
        WHEN data_exception THEN
            IF position('expected 1024 dimensions' IN SQLERRM) = 0 THEN
                RAISE;
            END IF;
    END;
END
$$;

DO $$
DECLARE
    checked_profile_id BIGINT;
    checked_offer_id BIGINT;
BEGIN
    SELECT id INTO checked_profile_id
      FROM candidate_profiles
     WHERE external_id = 'DB-CHECK-PROFILE';
    SELECT id INTO checked_offer_id
      FROM job_offers
     WHERE external_id = 'DB-CHECK-OFFER';

    BEGIN
        INSERT INTO match_results (profile_id, offer_id, engine, score, parts)
        VALUES (
            checked_profile_id,
            checked_offer_id,
            'db-check-invalid',
            1.1,
            '{}'
        );
        RAISE EXCEPTION 'la contrainte match_results.score est absente';
    EXCEPTION
        WHEN check_violation THEN NULL;
    END;

    INSERT INTO match_results (profile_id, offer_id, engine, score, parts)
    VALUES (
        checked_profile_id,
        checked_offer_id,
        'db-check',
        0.75,
        '{"skills": 0.8}'
    )
    ON CONFLICT (profile_id, offer_id, engine) DO UPDATE
    SET score = EXCLUDED.score,
        parts = EXCLUDED.parts;
END
$$;

COMMIT;

SELECT 'Schéma DB validé' AS result;
