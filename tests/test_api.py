import asyncio

import httpx

from ematching.api.app import create_app
from ematching.api.schemas import MAX_CV_TEXT_LENGTH
from ematching.matching.base import MatchResult
from ematching.prediction import Recommendation

VALID_PAYLOAD = {
    "profile": {
        "profile_id": "P-DEMO",
        "skills": ["techniques comptables", "principes budgétaires"],
        "years_experience": 5,
        "education_level": "Bac+5",
        "city": "Fès",
        "languages": ["Français", "Arabe"],
    },
    "limit": 2,
}
TEXT_PAYLOAD = {
    "profile_id": "P-TEXT",
    "text": "Compétences\nTechniques comptables\nVille\nFès",
    "limit": 2,
}


class FakeRecommender:
    def __init__(self):
        self.calls = []
        self.text_calls = []

    def recommend_profile(self, profile, k=5):
        self.calls.append((profile, k))
        return self._recommend(profile, k)

    def recommend_text(self, text, k=5):
        self.text_calls.append((text, k))
        profile = {
            "profile_id": "CV",
            "skills": "techniques comptables",
            "years_experience": None,
            "education_level": None,
            "city": "Fès",
            "languages": "",
            "cv_text": text,
        }
        return self._recommend(profile, k)

    @staticmethod
    def _recommend(profile, k):
        results = [
            MatchResult(
                offer_id="O0001",
                score=0.82,
                parts={"skills": 1.0, "experience": 0.8},
                common_skills=["techniques comptables"],
                missing_skills=["clôture comptable"],
            ),
            MatchResult(
                offer_id="O0002",
                score=0.61,
                parts={"skills": 0.5, "experience": 0.8},
                common_skills=["principes budgétaires"],
                missing_skills=[],
            ),
        ][:k]
        offers = [
            {
                "offer_id": result.offer_id,
                "title": f"Offre {result.offer_id}",
                "city": "Fès",
                "contract_type": "CDI",
            }
            for result in results
        ]
        warnings = (
            []
            if profile["skills"]
            else ["Aucune compétence reconnue : compléter la liste."]
        )
        return Recommendation(
            profile=profile, results=results, offers=offers, warnings=warnings
        )


class FakeRepository:
    def __init__(self, fail=False):
        self.fail = fail
        self.saved = []
        self.closed = False

    def save_prediction(self, profile, offers, results, engine):
        if self.fail:
            raise RuntimeError("base indisponible")
        self.saved.append((profile, offers, results, engine))

    def close(self):
        self.closed = True


def request(app, method, path, json=None):
    """Exécute une requête ASGI avec son cycle de vie, sans serveur ni modèle."""

    async def send():
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                return await client.request(method, path, json=json)

    return asyncio.run(send())


def test_health_returns_200():
    response = request(create_app(lambda: FakeRecommender()), "GET", "/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_returns_200_when_engine_is_available():
    response = request(create_app(lambda: FakeRecommender()), "GET", "/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_ready_returns_503_when_engine_is_unavailable():
    def unavailable():
        raise RuntimeError("chargement impossible")

    response = request(create_app(unavailable), "GET", "/ready")
    assert response.status_code == 503
    assert response.json() == {
        "detail": "Le moteur de recommandation est indisponible."
    }


def test_valid_request_returns_ordered_explained_recommendations():
    response = request(
        create_app(lambda: FakeRecommender()),
        "POST",
        "/api/v1/matching/predict",
        json=VALID_PAYLOAD,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["engine_version"] == "rule-semantic-v1"
    assert body["profile_id"] == "P-DEMO"
    assert [item["rank"] for item in body["recommendations"]] == [1, 2]
    assert [item["score"] for item in body["recommendations"]] == [0.82, 0.61]
    assert all(0 <= item["score"] <= 1 for item in body["recommendations"])
    assert all("common_skills" in item for item in body["recommendations"])
    assert all("missing_skills" in item for item in body["recommendations"])


def test_valid_text_request_calls_engine_and_persists_clean_profile_id():
    recommender = FakeRecommender()
    repository = FakeRepository()
    response = request(
        create_app(
            lambda: recommender,
            repository_factory=lambda: repository,
        ),
        "POST",
        "/api/v1/matching/predict-text",
        json={**TEXT_PAYLOAD, "text": f"  {TEXT_PAYLOAD['text']}  "},
    )
    assert response.status_code == 200
    assert response.json()["profile_id"] == "P-TEXT"
    assert recommender.text_calls == [(TEXT_PAYLOAD["text"], 2)]
    assert len(repository.saved) == 1
    assert repository.saved[0][0]["profile_id"] == "P-TEXT"
    assert repository.saved[0][0]["cv_text"] == TEXT_PAYLOAD["text"]


def test_text_request_rejects_blank_oversized_and_unknown_fields():
    app = create_app(lambda: FakeRecommender())
    for payload in [
        {**TEXT_PAYLOAD, "text": "   "},
        {**TEXT_PAYLOAD, "text": "x" * (MAX_CV_TEXT_LENGTH + 1)},
        {**TEXT_PAYLOAD, "debug": True},
    ]:
        response = request(
            app,
            "POST",
            "/api/v1/matching/predict-text",
            json=payload,
        )
        assert response.status_code == 422


def test_text_engine_failure_returns_understandable_500():
    class FailingRecommender:
        def recommend_text(self, text, k=5):
            raise ValueError("détail interne")

    response = request(
        create_app(lambda: FailingRecommender()),
        "POST",
        "/api/v1/matching/predict-text",
        json=TEXT_PAYLOAD,
    )
    assert response.status_code == 500
    assert response.json() == {
        "detail": "Le moteur n'a pas pu analyser le texte du CV."
    }


def test_limit_zero_returns_422():
    payload = {**VALID_PAYLOAD, "limit": 0}
    response = request(
        create_app(lambda: FakeRecommender()),
        "POST",
        "/api/v1/matching/predict",
        json=payload,
    )
    assert response.status_code == 422


def test_negative_experience_returns_422():
    profile = {**VALID_PAYLOAD["profile"], "years_experience": -1}
    payload = {**VALID_PAYLOAD, "profile": profile}
    response = request(
        create_app(lambda: FakeRecommender()),
        "POST",
        "/api/v1/matching/predict",
        json=payload,
    )
    assert response.status_code == 422


def test_unknown_fields_are_rejected():
    profile = {**VALID_PAYLOAD["profile"], "age": 35}
    payload = {**VALID_PAYLOAD, "profile": profile, "debug": True}
    response = request(
        create_app(lambda: FakeRecommender()),
        "POST",
        "/api/v1/matching/predict",
        json=payload,
    )
    assert response.status_code == 422


def test_profile_without_skills_returns_warning():
    profile = {**VALID_PAYLOAD["profile"], "skills": []}
    payload = {**VALID_PAYLOAD, "profile": profile}
    response = request(
        create_app(lambda: FakeRecommender()),
        "POST",
        "/api/v1/matching/predict",
        json=payload,
    )
    assert response.status_code == 200
    assert response.json()["warnings"] == [
        "Aucune compétence reconnue : compléter la liste."
    ]


def test_predict_returns_503_when_engine_is_unavailable():
    def unavailable():
        raise RuntimeError("chargement impossible")

    response = request(
        create_app(unavailable),
        "POST",
        "/api/v1/matching/predict",
        json=VALID_PAYLOAD,
    )
    assert response.status_code == 503


def test_ready_returns_503_when_configured_repository_is_unavailable():
    def unavailable():
        raise RuntimeError("connexion impossible")

    response = request(
        create_app(
            lambda: FakeRecommender(),
            repository_factory=unavailable,
        ),
        "GET",
        "/ready",
    )
    assert response.status_code == 503
    assert response.json() == {"detail": "La persistance est indisponible."}


def test_predict_persists_once_and_closes_repository():
    repository = FakeRepository()
    response = request(
        create_app(
            lambda: FakeRecommender(),
            repository_factory=lambda: repository,
        ),
        "POST",
        "/api/v1/matching/predict",
        json=VALID_PAYLOAD,
    )
    assert response.status_code == 200
    assert len(repository.saved) == 1
    profile, offers, results, engine = repository.saved[0]
    assert profile["profile_id"] == "P-DEMO"
    assert [offer["offer_id"] for offer in offers] == ["O0001", "O0002"]
    assert [result.offer_id for result in results] == ["O0001", "O0002"]
    assert engine == "rule-semantic-v1"
    assert repository.closed


def test_predict_returns_503_when_save_fails():
    response = request(
        create_app(
            lambda: FakeRecommender(),
            repository_factory=lambda: FakeRepository(fail=True),
        ),
        "POST",
        "/api/v1/matching/predict",
        json=VALID_PAYLOAD,
    )
    assert response.status_code == 503
    assert response.json() == {
        "detail": ("La prédiction a été calculée mais n'a pas pu être enregistrée.")
    }


def test_engine_failure_returns_understandable_500():
    class FailingRecommender:
        def recommend_profile(self, profile, k=5):
            raise ValueError("détail interne")

    response = request(
        create_app(lambda: FailingRecommender()),
        "POST",
        "/api/v1/matching/predict",
        json=VALID_PAYLOAD,
    )
    assert response.status_code == 500
    assert response.json() == {
        "detail": "Le moteur n'a pas pu calculer les recommandations."
    }


def test_injected_engine_is_loaded_once_and_called_with_adapted_profile():
    fake = FakeRecommender()
    factory_calls = []

    def factory():
        factory_calls.append(True)
        return fake

    response = request(
        create_app(factory),
        "POST",
        "/api/v1/matching/predict",
        json=VALID_PAYLOAD,
    )
    assert response.status_code == 200
    assert len(factory_calls) == 1
    assert fake.calls == [
        (
            {
                "profile_id": "P-DEMO",
                "skills": "techniques comptables|principes budgétaires",
                "years_experience": 5.0,
                "education_level": "Bac+5",
                "city": "Fès",
                "languages": "Français|Arabe",
            },
            2,
        )
    ]


def test_model_info_describes_lightweight_mode():
    response = request(
        create_app(lambda: FakeRecommender(), model="none"),
        "GET",
        "/api/v1/models/info",
    )
    assert response.status_code == 200
    assert response.json() == {
        "engine_version": "rule-semantic-v1",
        "model": "none",
        "embeddings_enabled": False,
        "available": True,
    }
