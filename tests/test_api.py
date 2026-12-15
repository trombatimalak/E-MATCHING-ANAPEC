import asyncio
from pathlib import Path

import httpx

from ematching.api.app import create_app
from ematching.api.schemas import MAX_CV_TEXT_LENGTH
from ematching.api.uploads import MAX_CV_FILE_SIZE
from ematching.cv_parser import UnsupportedCVError
from ematching.matching.base import MatchResult
from ematching.prediction import Recommendation, Recommender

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
        self.file_calls = []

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

    def recommend(self, cv_path, k=5):
        path = Path(cv_path)
        self.file_calls.append((path, k, path.read_bytes(), path.exists()))
        profile = {
            "profile_id": "CV",
            "skills": "techniques comptables",
            "years_experience": None,
            "education_level": None,
            "city": "Fès",
            "languages": "",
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


def request(app, method, path, json=None, files=None, data=None):
    """Exécute une requête ASGI avec son cycle de vie, sans serveur ni modèle."""

    async def send():
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                return await client.request(
                    method, path, json=json, files=files, data=data
                )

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
    assert body["engine_version"] == "rule-semantic-v2"
    assert body["profile_id"] == "P-DEMO"
    assert [item["rank"] for item in body["recommendations"]] == [1, 2]
    assert [item["score"] for item in body["recommendations"]] == [0.82, 0.61]
    assert all(0 <= item["score"] <= 1 for item in body["recommendations"])
    assert all("common_skills" in item for item in body["recommendations"])
    assert all("missing_skills" in item for item in body["recommendations"])


def test_real_v2_rules_are_used_and_exposed_by_api_without_embeddings():
    offers = [
        {
            "offer_id": "O-CONTEXT-OK",
            "title": "comptable junior",
            "city": "Fès",
            "contract_type": "CDI",
            "education_level": "Bac",
            "min_experience_years": 1,
            "required_skills": "techniques comptables",
            "nice_to_have_skills": "",
        },
        {
            "offer_id": "O-CONTEXT-KO",
            "title": "expert-comptable",
            "city": "Agadir",
            "contract_type": "Intérim",
            "education_level": "Bac+5",
            "min_experience_years": 1,
            "required_skills": "techniques comptables",
            "nice_to_have_skills": "",
        },
    ]
    payload = {
        "profile": {
            "profile_id": "P-V2",
            "skills": ["techniques comptables"],
            "years_experience": 1,
            "education_level": "Bac",
            "city": "Fès",
            "languages": [],
            "contract_preference": ["CDI"],
        },
        "limit": 2,
    }
    app = create_app(lambda: Recommender(offers=offers, model=None))

    response = request(app, "POST", "/api/v1/matching/predict", json=payload)

    assert response.status_code == 200
    recommendations = response.json()["recommendations"]
    assert [item["offer_id"] for item in recommendations] == [
        "O-CONTEXT-OK",
        "O-CONTEXT-KO",
    ]
    expected_context_parts = {
        "location": 1.0,
        "education": 1.0,
        "level": 1.0,
        "contract": 1.0,
    }
    assert {
        key: recommendations[0]["parts"][key] for key in expected_context_parts
    } == expected_context_parts
    expected_mismatch_parts = {
        "location": 0.0,
        "education": 0.0,
        "level": 0.0,
        "contract": 0.0,
    }
    assert {
        key: recommendations[1]["parts"][key] for key in expected_mismatch_parts
    } == expected_mismatch_parts
    assert recommendations[0]["relevance"] == recommendations[1]["relevance"]
    assert recommendations[0]["context"] > recommendations[1]["context"]
    assert recommendations[0]["score"] > recommendations[1]["score"]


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


def test_valid_pdf_upload_calls_engine_persists_and_deletes_temporary_file():
    recommender = FakeRecommender()
    repository = FakeRepository()
    content = b"%PDF-1.7\nCV de test"
    response = request(
        create_app(
            lambda: recommender,
            repository_factory=lambda: repository,
        ),
        "POST",
        "/api/v1/matching/predict-file",
        files={"file": ("cv.pdf", content, "application/pdf")},
        data={"profile_id": " P-FILE ", "limit": "2"},
    )

    assert response.status_code == 200
    assert response.json()["profile_id"] == "P-FILE"
    path, limit, saved_content, existed_during_call = recommender.file_calls[0]
    assert (path.suffix, limit, saved_content, existed_during_call) == (
        ".pdf",
        2,
        content,
        True,
    )
    assert not path.exists()
    assert repository.saved[0][0]["profile_id"] == "P-FILE"


def test_valid_docx_upload_is_accepted():
    recommender = FakeRecommender()
    content = b"PK\x03\x04contenu-docx-simule"
    response = request(
        create_app(lambda: recommender),
        "POST",
        "/api/v1/matching/predict-file",
        files={
            "file": (
                "cv.docx",
                content,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"profile_id": "P-DOCX"},
    )

    assert response.status_code == 200
    assert recommender.file_calls[0][0].suffix == ".docx"
    assert not recommender.file_calls[0][0].exists()


def test_file_upload_rejects_extension_mime_signature_and_blank_profile_id():
    cases = [
        (("cv.txt", b"texte", "text/plain"), "P-1", 415),
        (("cv.pdf", b"%PDF-1.7", "text/plain"), "P-1", 415),
        (("cv.pdf", b"pas-un-pdf", "application/pdf"), "P-1", 422),
        (("cv.pdf", b"%PDF-1.7", "application/pdf"), "   ", 422),
    ]
    for file_value, profile_id, expected_status in cases:
        response = request(
            create_app(lambda: FakeRecommender()),
            "POST",
            "/api/v1/matching/predict-file",
            files={"file": file_value},
            data={"profile_id": profile_id},
        )
        assert response.status_code == expected_status


def test_file_upload_rejects_oversized_file_and_invalid_limit():
    oversized = b"%PDF-" + b"x" * MAX_CV_FILE_SIZE
    response = request(
        create_app(lambda: FakeRecommender()),
        "POST",
        "/api/v1/matching/predict-file",
        files={"file": ("cv.pdf", oversized, "application/pdf")},
        data={"profile_id": "P-1"},
    )
    assert response.status_code == 413

    response = request(
        create_app(lambda: FakeRecommender()),
        "POST",
        "/api/v1/matching/predict-file",
        files={"file": ("cv.pdf", b"%PDF-1.7", "application/pdf")},
        data={"profile_id": "P-1", "limit": "0"},
    )
    assert response.status_code == 422


def test_scanned_cv_returns_explicit_422_and_deletes_temporary_file():
    class ScannedCVRecommender:
        path = None

        def recommend(self, cv_path, k=5):
            self.path = Path(cv_path)
            raise UnsupportedCVError(
                "Aucun texte trouvé : CV scanné non pris en charge"
            )

    recommender = ScannedCVRecommender()
    response = request(
        create_app(lambda: recommender),
        "POST",
        "/api/v1/matching/predict-file",
        files={"file": ("scan.pdf", b"%PDF-1.7", "application/pdf")},
        data={"profile_id": "P-SCAN"},
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "Aucun texte trouvé : CV scanné non pris en charge"
    }
    assert recommender.path is not None
    assert not recommender.path.exists()


def test_file_engine_failure_returns_understandable_500():
    class FailingRecommender:
        def recommend(self, cv_path, k=5):
            raise ValueError("détail interne")

    response = request(
        create_app(lambda: FailingRecommender()),
        "POST",
        "/api/v1/matching/predict-file",
        files={"file": ("cv.pdf", b"%PDF-1.7", "application/pdf")},
        data={"profile_id": "P-FAIL"},
    )
    assert response.status_code == 500
    assert response.json() == {"detail": "Le moteur n'a pas pu analyser le fichier CV."}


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
    assert engine == "rule-semantic-v2"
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
                "contract_preference": "",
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
        "engine_version": "rule-semantic-v2",
        "model": "none",
        "embeddings_enabled": False,
        "available": True,
    }
