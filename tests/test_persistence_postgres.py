import asyncio
import os

import httpx
import psycopg
import pytest

from ematching.api.app import create_app
from ematching.matching.base import MatchResult
from ematching.persistence.postgres import PostgresPredictionRepository
from ematching.prediction import Recommendation

DATABASE_URL = os.getenv("EMATCHING_TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not DATABASE_URL,
    reason="EMATCHING_TEST_DATABASE_URL absent : intégration PostgreSQL non demandée",
)


def _cleanup(database_url):
    with psycopg.connect(database_url, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                DELETE FROM candidate_profiles
                 WHERE external_id IN ('P-PERSIST-TEST', 'P-PERSIST-API')
                """)
            cursor.execute("""
                DELETE FROM job_offers
                 WHERE external_id IN ('O-PERSIST-TEST', 'O-PERSIST-API')
                """)


def _request(app, payload):
    async def send():
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                return await client.post(
                    "/api/v1/matching/predict",
                    json=payload,
                )

    return asyncio.run(send())


def test_postgres_repository_round_trip_and_replaces_results():
    _cleanup(DATABASE_URL)
    repository = PostgresPredictionRepository.from_url(DATABASE_URL)
    profile = {
        "profile_id": "P-PERSIST-TEST",
        "skills": "techniques comptables|principes budgétaires",
        "years_experience": 2.5,
        "education_level": "Bac+3",
        "city": "Fès",
        "languages": "Français|Arabe",
        "synthetic": True,
    }
    offer = {
        "offer_id": "O-PERSIST-TEST",
        "title": "Comptable de contrôle",
        "city": "Fès",
        "contract_type": "CDI",
        "education_level": "Bac+3",
        "min_experience_years": 2,
        "required_skills": "techniques comptables|clôture comptable",
        "nice_to_have_skills": "principes budgétaires",
        "synthetic": True,
    }
    first = MatchResult(
        offer_id="O-PERSIST-TEST",
        score=0.75,
        parts={"skills": 0.5, "experience": 1.0},
        common_skills=["techniques comptables"],
        missing_skills=["clôture comptable"],
    )

    try:
        repository.save_prediction(profile, [offer], [first], "integration-test")

        stored_profile = repository.get_profile("P-PERSIST-TEST")
        assert stored_profile["years_experience"] == 2.5
        assert stored_profile["skills"] == [
            "techniques comptables",
            "principes budgétaires",
        ]
        assert stored_profile["languages"] == ["Français", "Arabe"]

        stored_offer = repository.get_offer("O-PERSIST-TEST")
        assert stored_offer["required_skills"] == [
            "techniques comptables",
            "clôture comptable",
        ]
        assert stored_offer["nice_to_have_skills"] == ["principes budgétaires"]

        assert repository.list_results("P-PERSIST-TEST", "integration-test") == [first]

        replacement = MatchResult(
            offer_id="O-PERSIST-TEST",
            score=0.9,
            parts={"skills": 1.0},
            common_skills=["techniques comptables", "clôture comptable"],
            missing_skills=[],
        )
        repository.save_prediction(
            profile,
            [offer],
            [replacement],
            "integration-test",
        )
        assert repository.list_results("P-PERSIST-TEST", "integration-test") == [
            replacement
        ]
    finally:
        repository.close()
        _cleanup(DATABASE_URL)


def test_api_persists_prediction_with_injected_recommender():
    class IntegrationRecommender:
        def recommend_profile(self, profile, k=5):
            result = MatchResult(
                offer_id="O-PERSIST-API",
                score=0.8,
                parts={"skills": 1.0},
                common_skills=["techniques comptables"],
                missing_skills=[],
            )
            offer = {
                "offer_id": "O-PERSIST-API",
                "title": "Offre API de contrôle",
                "city": "Fès",
                "contract_type": "CDI",
                "required_skills": "techniques comptables",
                "synthetic": True,
            }
            return Recommendation(
                profile=profile,
                results=[result][:k],
                offers=[offer][:k],
            )

    payload = {
        "profile": {
            "profile_id": "P-PERSIST-API",
            "skills": ["techniques comptables"],
            "years_experience": 3.5,
            "education_level": "Bac+3",
            "city": "Fès",
            "languages": ["Français"],
        },
        "limit": 1,
    }
    _cleanup(DATABASE_URL)
    try:
        response = _request(
            create_app(
                lambda: IntegrationRecommender(),
                database_url=DATABASE_URL,
            ),
            payload,
        )
        assert response.status_code == 200

        repository = PostgresPredictionRepository.from_url(DATABASE_URL)
        try:
            assert repository.get_profile("P-PERSIST-API")["years_experience"] == 3.5
            assert repository.get_offer("O-PERSIST-API")["title"] == (
                "Offre API de contrôle"
            )
            results = repository.list_results(
                "P-PERSIST-API",
                "rule-semantic-v1",
            )
            assert [result.offer_id for result in results] == ["O-PERSIST-API"]
        finally:
            repository.close()
    finally:
        _cleanup(DATABASE_URL)
