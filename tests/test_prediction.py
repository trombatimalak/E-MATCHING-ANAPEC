from collections import Counter

import numpy as np
import pandas as pd
import pytest

from ematching.data import PROCESSED_DIR, PROJECT_ROOT
from ematching.matching.semantic import CONFIG
from ematching.prediction import Recommender

CV_DIR = PROJECT_ROOT / "data" / "samples" / "cv"
# Métier des offres (pour vérifier les résultats ; jamais donné au moteur).
JOB_OF = dict(
    pd.read_csv(PROCESSED_DIR / "offers.csv")[["offer_id", "target_job"]].values
)


@pytest.fixture(scope="module")
def recommender():
    return Recommender(model=None)  # sans embeddings : rapide, rien à télécharger


def top_jobs(result):
    return Counter(JOB_OF[r.offer_id] for r in result.results)


@pytest.mark.parametrize(
    "cv_file, job",
    [
        ("cv_01_developpeur_junior.pdf", "developpeur"),
        ("cv_03_comptable.pdf", "comptable"),
        ("cv_06_charge_rh.docx", "rh"),
    ],
)
def test_cv_gets_offers_of_its_job(recommender, cv_file, job):
    result = recommender.recommend(CV_DIR / cv_file)
    assert len(result.results) == 5
    assert top_jobs(result)[job] >= 4


def test_result_is_explained(recommender):
    result = recommender.recommend(CV_DIR / "cv_03_comptable.pdf")
    best = result.results[0]
    assert result.profile["education_level"] == "Bac+3"
    assert all(
        m.method in {"exact", "synonyme", "forme", "approché"} for m in result.skills
    )
    assert best.common_skills and set(best.parts) >= {"skills", "experience"}
    assert result.offers[0]["offer_id"] == best.offer_id
    assert "target_job" not in result.offers[0]  # le métier source n'est pas exposé


def test_corrected_profile_and_warnings(recommender):
    result = recommender.recommend_text("Bonjour, je cherche un emploi.")
    assert "Aucune compétence reconnue : compléter la liste." in result.warnings
    corrected = {**result.profile, "skills": "comptabilité|écritures comptables"}
    assert top_jobs(recommender.recommend_profile(corrected))["comptable"] >= 3


class CountingEncoder:
    """Faux modèle qui compte les textes encodés."""

    spec = {"skill_threshold": 0.99}

    def __init__(self):
        self.encoded = 0

    def _encode(self, texts):
        self.encoded += len(texts)
        rng = np.random.default_rng(0)
        rows = rng.normal(size=(len(texts), 8))
        return rows / np.linalg.norm(rows, axis=1, keepdims=True)

    encode_queries = encode_documents = _encode


def test_offers_are_encoded_once():
    encoder = CountingEncoder()
    recommender = Recommender(encoder=encoder)
    after_warm_up = encoder.encoded
    recommender.recommend(CV_DIR / "cv_03_comptable.pdf")
    recommender.recommend(CV_DIR / "cv_03_comptable.pdf")
    # Après le préchauffage, seules les compétences du CV sont encodées (une fois).
    assert encoder.encoded - after_warm_up <= len(
        recommender.recommend(CV_DIR / "cv_03_comptable.pdf").skills
    )


def test_a_priori_weights_by_default_learned_only_on_request(tmp_path):
    # gold_100 : les pondérations apprises font moins bien que l'a priori.
    assert Recommender(model=None).weights_path == CONFIG
    learned = tmp_path / "learned.toml"
    learned.write_text("[weights]\nskills = 1.0\n", encoding="utf-8")
    recommender = Recommender(model=None, weights_path=learned)
    assert recommender.engine.weights == {"skills": 1.0}


def test_result_is_json_ready(recommender):
    import json

    data = recommender.recommend(CV_DIR / "cv_03_comptable.pdf").to_dict()
    text = json.dumps(data, ensure_ascii=False)  # ne doit pas lever d'erreur
    assert "NaN" not in text
    assert data["results"][0]["relevance"] is not None
    assert set(data) == {"profile", "skills", "results", "offers", "warnings"}


def test_contract_preference_changes_the_ranking(recommender):
    profile = recommender.recommend(CV_DIR / "cv_03_comptable.pdf").profile
    before = recommender.recommend_profile(profile, k=5)
    cdi = recommender.recommend_profile({**profile, "contract_preference": "CDI"}, k=5)
    assert before.offers[0]["contract_type"] != "CDI"
    assert cdi.offers[0]["contract_type"] == "CDI"  # l'offre en CDI passe devant
