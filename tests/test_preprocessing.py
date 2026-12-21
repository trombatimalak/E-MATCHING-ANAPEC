import pandas as pd
import pytest

from ematching.preprocessing import (
    clean_dataframe,
    clean_skill_column,
    dedupe_skills,
    find_issues,
    split_skills,
)


def test_split_skills_ignores_empty_values():
    assert split_skills("a|b||c") == ["a", "b", "c"]
    assert split_skills(float("nan")) == []


def test_dedupe_skills_ignores_case_and_accents():
    assert dedupe_skills(["Gérer", "gerer", "Budget"]) == ["Gérer", "Budget"]


def test_clean_skill_column():
    """Vérifier le nettoyage des compétences dans une colonne."""
    series = pd.Series(["Python|python|SQL", None, "Spark||Spark"])

    result = clean_skill_column(series)

    assert result.tolist() == ["Python|SQL", "", "Spark"]


def test_clean_dataframe():
    """Vérifier la suppression des profils dupliqués."""
    data = pd.DataFrame(
        {
            "profile_id": ["P1", "P1", "P2"],
            "skills": ["Python|python", "Java", "SQL|sql"],
        }
    )

    result = clean_dataframe(data, "profile_id", ["skills"])

    assert result["profile_id"].tolist() == ["P1", "P2"]
    assert result["skills"].tolist() == ["Python", "SQL"]


@pytest.fixture
def datasets():
    """Créer des données synthétiques pour les tests."""
    profiles = pd.DataFrame(
        {
            "profile_id": ["P1", "P2"],
            "skills": ["Python|SQL", "Spark"],
            "cv_text": ["CV fictif 1", "CV fictif 2"],
            "desired_job": ["Développeur", "Data Engineer"],
            "years_experience": [2, 3],
            "synthetic": [True, True],
        }
    )

    offers = pd.DataFrame(
        {
            "offer_id": ["O1", "O2"],
            "required_skills": ["Python", "Spark"],
            "description": ["Offre fictive 1", "Offre fictive 2"],
            "title": ["Développeur", "Data Engineer"],
            "min_experience_years": [1, 2],
            "synthetic": [True, True],
        }
    )

    pairs = pd.DataFrame(
        {
            "profile_id": ["P1", "P2"],
            "offer_id": ["O1", "O2"],
            "split": ["train", "test"],
        }
    )

    test_grid = pd.DataFrame(
        {
            "profile_id": ["P2"],
            "offer_id": ["O2"],
        }
    )

    return profiles, offers, pairs, test_grid


def test_find_issues_valid_data(datasets):
    """Vérifier qu'un dataset valide ne contient aucune anomalie."""
    assert find_issues(*datasets) == []


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("missing_skill", "profiles.skills : 1 valeurs manquantes"),
        ("negative_experience", "expérience négative dans profiles"),
        ("not_synthetic", "des lignes ne sont pas marquées synthetic"),
        ("duplicate_skills", "doublons de compétences dans profiles"),
        ("unknown_offer", "paires avec des identifiants inconnus"),
        ("train_test_leak", "FUITE : profils présents dans train et test"),
        ("invalid_grid", "grille de test : 0 lignes au lieu de 1"),
        ("duplicate_profile", "profile_id non uniques"),
        ("duplicate_offer", "offer_id non uniques"),
    ],
)
def test_find_issues_detects_anomalies(datasets, field, expected):
    """Vérifier la détection des principales anomalies."""
    profiles, offers, pairs, test_grid = (item.copy(deep=True) for item in datasets)

    if field == "missing_skill":
        profiles.loc[0, "skills"] = None
    elif field == "negative_experience":
        profiles.loc[0, "years_experience"] = -1
    elif field == "not_synthetic":
        profiles.loc[0, "synthetic"] = False
    elif field == "duplicate_skills":
        profiles.loc[0, "skills"] = "Python|python"
    elif field == "unknown_offer":
        pairs.loc[0, "offer_id"] = "O-INCONNUE"
    elif field == "train_test_leak":
        pairs.loc[1, "profile_id"] = "P1"
    elif field == "invalid_grid":
        test_grid = test_grid.iloc[0:0].copy()
    elif field == "duplicate_profile":
        profiles.loc[1, "profile_id"] = "P1"
    elif field == "duplicate_offer":
        offers.loc[1, "offer_id"] = "O1"

    assert expected in find_issues(profiles, offers, pairs, test_grid)
