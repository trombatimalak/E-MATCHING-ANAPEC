-- Champs nécessaires pour relire exactement les entrées du moteur de matching.
-- Migration réexécutable pour les volumes créés avant la persistance v1.

BEGIN;

ALTER TABLE candidate_profiles
    ALTER COLUMN years_experience TYPE DOUBLE PRECISION
        USING years_experience::DOUBLE PRECISION,
    ALTER COLUMN years_experience DROP NOT NULL,
    ALTER COLUMN years_experience DROP DEFAULT,
    ADD COLUMN IF NOT EXISTS skills TEXT[] NOT NULL DEFAULT '{}';

ALTER TABLE job_offers
    ADD COLUMN IF NOT EXISTS required_skills TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS nice_to_have_skills TEXT[] NOT NULL DEFAULT '{}';

COMMIT;
