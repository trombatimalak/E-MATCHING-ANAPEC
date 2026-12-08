"""Repository PostgreSQL pour les prédictions de matching."""

import math

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from ematching.features import split_skills
from ematching.matching.base import MatchResult
from ematching.persistence.base import PersistenceError


def _optional(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return value


def _boolean(value, default: bool = False) -> bool:
    value = _optional(value)
    return default if value is None else bool(value)


class PostgresPredictionRepository:
    """Persistance atomique, sans logique de calcul de matching."""

    def __init__(self, connection: psycopg.Connection):
        self._connection = connection

    @classmethod
    def from_url(cls, database_url: str) -> "PostgresPredictionRepository":
        connection = psycopg.connect(
            database_url,
            autocommit=True,
            row_factory=dict_row,
        )
        return cls(connection)

    def save_prediction(
        self,
        profile: dict,
        offers: list[dict],
        results: list[MatchResult],
        engine: str,
    ) -> None:
        offer_by_id = {offer.get("offer_id"): offer for offer in offers}
        missing = [
            result.offer_id for result in results if result.offer_id not in offer_by_id
        ]
        if missing:
            raise PersistenceError(
                f"Détails d'offres absents pour les résultats : {', '.join(missing)}"
            )

        try:
            with self._connection.transaction():
                with self._connection.cursor() as cursor:
                    profile_db_id = self._upsert_profile(cursor, profile)
                    offer_ids = {
                        offer_id: self._upsert_offer(cursor, offer_by_id[offer_id])
                        for offer_id in dict.fromkeys(
                            result.offer_id for result in results
                        )
                    }
                    cursor.execute(
                        """
                        DELETE FROM match_results
                         WHERE profile_id = %s
                           AND engine = %s
                        """,
                        (profile_db_id, engine),
                    )
                    for result in results:
                        cursor.execute(
                            """
                            INSERT INTO match_results (
                                profile_id,
                                offer_id,
                                engine,
                                score,
                                parts,
                                common_skills,
                                missing_skills
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                            """,
                            (
                                profile_db_id,
                                offer_ids[result.offer_id],
                                engine,
                                result.score,
                                Jsonb(result.parts),
                                result.common_skills,
                                result.missing_skills,
                            ),
                        )
        except psycopg.Error as error:
            raise PersistenceError("Impossible d'enregistrer la prédiction.") from error

    @staticmethod
    def _upsert_profile(cursor, profile: dict) -> int:
        profile_id = profile.get("profile_id")
        if not profile_id:
            raise PersistenceError("Le profil doit avoir un profile_id.")
        cursor.execute(
            """
            INSERT INTO candidate_profiles (
                external_id,
                education_level,
                years_experience,
                city,
                languages,
                skills,
                cv_text,
                synthetic
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (external_id) DO UPDATE
            SET education_level = EXCLUDED.education_level,
                years_experience = EXCLUDED.years_experience,
                city = EXCLUDED.city,
                languages = EXCLUDED.languages,
                skills = EXCLUDED.skills,
                cv_text = EXCLUDED.cv_text,
                synthetic = EXCLUDED.synthetic,
                updated_at = now()
            RETURNING id
            """,
            (
                profile_id,
                _optional(profile.get("education_level")),
                _optional(profile.get("years_experience")),
                _optional(profile.get("city")),
                split_skills(profile.get("languages")),
                split_skills(profile.get("skills")),
                _optional(profile.get("cv_text")),
                _boolean(profile.get("synthetic")),
            ),
        )
        return cursor.fetchone()["id"]

    @staticmethod
    def _upsert_offer(cursor, offer: dict) -> int:
        offer_id = offer.get("offer_id")
        if not offer_id:
            raise PersistenceError("L'offre doit avoir un offer_id.")
        title = offer.get("title")
        if not title:
            raise PersistenceError("L'offre doit avoir un titre.")
        cursor.execute(
            """
            INSERT INTO job_offers (
                external_id,
                title,
                sector,
                city,
                contract_type,
                education_level,
                min_experience_years,
                required_skills,
                nice_to_have_skills,
                description,
                synthetic
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (external_id) DO UPDATE
            SET title = EXCLUDED.title,
                sector = EXCLUDED.sector,
                city = EXCLUDED.city,
                contract_type = EXCLUDED.contract_type,
                education_level = EXCLUDED.education_level,
                min_experience_years = EXCLUDED.min_experience_years,
                required_skills = EXCLUDED.required_skills,
                nice_to_have_skills = EXCLUDED.nice_to_have_skills,
                description = EXCLUDED.description,
                synthetic = EXCLUDED.synthetic,
                updated_at = now()
            RETURNING id
            """,
            (
                offer_id,
                title,
                _optional(offer.get("sector")),
                _optional(offer.get("city")),
                _optional(offer.get("contract_type")),
                _optional(offer.get("education_level")),
                _optional(offer.get("min_experience_years")) or 0,
                split_skills(offer.get("required_skills")),
                split_skills(offer.get("nice_to_have_skills")),
                _optional(offer.get("description")),
                _boolean(offer.get("synthetic")),
            ),
        )
        return cursor.fetchone()["id"]

    def get_profile(self, profile_id: str) -> dict | None:
        try:
            with self._connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT external_id AS profile_id,
                           education_level,
                           years_experience,
                           city,
                           languages,
                           skills,
                           cv_text,
                           synthetic
                      FROM candidate_profiles
                     WHERE external_id = %s
                    """,
                    (profile_id,),
                )
                row = cursor.fetchone()
                return dict(row) if row else None
        except psycopg.Error as error:
            raise PersistenceError("Impossible de relire le profil.") from error

    def get_offer(self, offer_id: str) -> dict | None:
        try:
            with self._connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT external_id AS offer_id,
                           title,
                           sector,
                           city,
                           contract_type,
                           education_level,
                           min_experience_years,
                           required_skills,
                           nice_to_have_skills,
                           description,
                           synthetic
                      FROM job_offers
                     WHERE external_id = %s
                    """,
                    (offer_id,),
                )
                row = cursor.fetchone()
                return dict(row) if row else None
        except psycopg.Error as error:
            raise PersistenceError("Impossible de relire l'offre.") from error

    def list_results(self, profile_id: str, engine: str) -> list[MatchResult]:
        try:
            with self._connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT job_offers.external_id AS offer_id,
                           match_results.score,
                           match_results.parts,
                           match_results.common_skills,
                           match_results.missing_skills
                      FROM match_results
                      JOIN candidate_profiles
                        ON candidate_profiles.id = match_results.profile_id
                      JOIN job_offers
                        ON job_offers.id = match_results.offer_id
                     WHERE candidate_profiles.external_id = %s
                       AND match_results.engine = %s
                     ORDER BY match_results.score DESC,
                              job_offers.external_id
                    """,
                    (profile_id, engine),
                )
                return [
                    MatchResult(
                        offer_id=row["offer_id"],
                        score=row["score"],
                        parts=row["parts"],
                        common_skills=row["common_skills"],
                        missing_skills=row["missing_skills"],
                    )
                    for row in cursor.fetchall()
                ]
        except psycopg.Error as error:
            raise PersistenceError("Impossible de relire les résultats.") from error

    def close(self) -> None:
        self._connection.close()
