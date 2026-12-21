"""Sélection de configuration du moteur : validation, choix, seuils sur le test.

Domaine pur : pas de FastAPI, pas de PostgreSQL, pas de MLflow. Les moteurs sont
injectés (n'importe quel MatchingEngine) ; les métriques viennent de
ematching.evaluation (aucune réimplémentation).

Principe :
1. chaque configuration est évaluée sur la grille de VALIDATION ;
2. select_best retient la meilleure valeur de la métrique choisie ;
3. seule la configuration retenue est évaluée sur la grille de TEST, puis
   comparée aux seuils minimaux (check_threshold). Le test ne sert jamais à choisir.
"""

import math
import time
import tomllib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from ematching.evaluation import K, RELEVANT, evaluate_rankings
from ematching.features import FORBIDDEN
from ematching.matching.ml_ranker import learn_weights
from ematching.matching.semantic import RELEVANCE_CRITERIA

# Métriques produites par evaluation.evaluate_rankings (mêmes noms).
KNOWN_METRICS = (f"P@{K}", f"R@{K}", "MRR", f"NDCG@{K}")


@dataclass(frozen=True)
class Grid:
    """Profils x offres à classer, avec le label de chaque paire."""

    profiles: list[dict]
    offers: list[dict]
    labels: dict[tuple[str, str], int]


@dataclass
class ConfigResult:
    """Résultat d'une configuration sur une grille."""

    name: str
    params: dict
    metrics: dict[str, float]
    seconds_per_profile: float
    extra: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ThresholdCheck:
    passed: bool
    reasons: list[str]


def drop_forbidden(table: pd.DataFrame) -> pd.DataFrame:
    """Retire les colonnes qui ont servi à construire les labels."""
    return table.drop(columns=list(FORBIDDEN), errors="ignore")


GRID_COLUMNS = ("profile_id", "offer_id", "silver_label")


def validate_grid(
    grid: pd.DataFrame, profiles: pd.DataFrame, offers: pd.DataFrame
) -> None:
    """Lève ValueError si la grille ne permet pas un classement complet.

    Attendu : colonnes GRID_COLUMNS, labels 0/1/2, chaque profil croisé une
    seule fois avec chaque offre, identifiants présents dans profils et offres."""
    missing = [column for column in GRID_COLUMNS if column not in grid.columns]
    if missing:
        raise ValueError(f"colonnes manquantes dans la grille : {missing}")
    if grid.empty:
        raise ValueError("grille vide")
    if not grid["silver_label"].isin([0, 1, 2]).all():
        raise ValueError("labels attendus : 0, 1 ou 2")
    if grid.duplicated(["profile_id", "offer_id"]).any():
        raise ValueError("paires profil-offre en double dans la grille")
    n_profiles, n_offers = grid["profile_id"].nunique(), grid["offer_id"].nunique()
    if len(grid) != n_profiles * n_offers:
        raise ValueError(
            f"grille incomplète : {len(grid)} paires pour {n_profiles} profils "
            f"x {n_offers} offres"
        )
    unknown_profiles = set(grid["profile_id"]) - set(profiles["profile_id"])
    unknown_offers = set(grid["offer_id"]) - set(offers["offer_id"])
    if unknown_profiles or unknown_offers:
        raise ValueError(
            f"identifiants inconnus : {len(unknown_profiles)} profil(s), "
            f"{len(unknown_offers)} offre(s)"
        )


def load_grid(grid: pd.DataFrame, profiles: pd.DataFrame, offers: pd.DataFrame) -> Grid:
    """Grille (profile_id, offer_id, silver_label) -> profils, offres, labels.

    La grille est d'abord contrôlée (validate_grid). Les colonnes interdites
    (FORBIDDEN) sont retirées avant d'être données aux moteurs."""
    validate_grid(grid, profiles, offers)
    profiles = drop_forbidden(profiles)
    offers = drop_forbidden(offers)
    profiles = profiles[profiles["profile_id"].isin(grid["profile_id"])]
    offers = offers[offers["offer_id"].isin(grid["offer_id"])]
    labels = {
        (p, o): int(label)
        for p, o, label in zip(
            grid["profile_id"], grid["offer_id"], grid["silver_label"]
        )
    }
    return Grid(profiles.to_dict("records"), offers.to_dict("records"), labels)


def evaluate_engine(engine, profiles, offers, labels) -> tuple[dict, float]:
    """Mesures moyennes et temps moyen (secondes) pour classer un profil.

    Chaque profil est classé sur toutes les offres de la grille (classement
    complet), puis evaluate_rankings calcule P@5, R@5, MRR et NDCG@5."""
    rankings, start = [], time.perf_counter()
    for profile in profiles:
        results = engine.rank(profile, offers, k=len(offers))  # classement complet
        rankings.append([labels[(profile["profile_id"], r.offer_id)] for r in results])
    seconds = (time.perf_counter() - start) / len(profiles)
    return evaluate_rankings(rankings), seconds


def max_precision_at_k(profiles, offers, labels, k: int = K) -> float:
    """Meilleure Precision@k possible : peu de profils ont k offres pertinentes."""
    n_relevant = [
        sum(labels[(p["profile_id"], o["offer_id"])] == RELEVANT for o in offers)
        for p in profiles
    ]
    return sum(min(n, k) / k for n in n_relevant) / len(n_relevant)


def learn_relevance_weights(
    engine,
    pairs: pd.DataFrame,
    profiles: dict[str, dict],
    offers: dict[str, dict],
    excluded_profiles: Iterable[str] = (),
) -> dict:
    """Apprend les pondérations de pertinence sur des paires étiquetées.

    Les critères sont calculés par le moteur (le même que pour le classement),
    puis learn_weights (régression logistique) en déduit les pondérations.
    Seuls les critères de RELEVANCE_CRITERIA sont appris : le contexte est réglé
    à part. Les paires dont le profil est dans excluded_profiles (par exemple
    les profils de validation) sont retirées avant l'apprentissage.

    Retourne le résultat de learn_weights, plus n_pairs et n_excluded."""
    excluded = set(excluded_profiles)
    keep = ~pairs["profile_id"].isin(excluded)
    used = pairs[keep]
    parts = [
        {
            name: value
            for name, value in engine.score(profiles[p], offers[o]).parts.items()
            if name in RELEVANCE_CRITERIA
        }
        for p, o in zip(used["profile_id"], used["offer_id"])
    ]
    result = learn_weights(parts, used["silver_label"].tolist())
    return {**result, "n_pairs": len(used), "n_excluded": int((~keep).sum())}


def select_best(
    results: Sequence[ConfigResult], metric: str
) -> tuple[ConfigResult, list[str]]:
    """Configuration avec la meilleure valeur de `metric` (sur la validation).

    Égalité : la première dans l'ordre de déclaration gagne (déterministe).
    Retourne (meilleure, noms de toutes les configurations à égalité)."""
    if not results:
        raise ValueError("Aucune configuration à comparer")
    missing = [r.name for r in results if metric not in r.metrics]
    if missing:
        raise KeyError(f"Métrique {metric!r} absente pour : {', '.join(missing)}")
    best_value = max(r.metrics[metric] for r in results)
    ties = [
        r
        for r in results
        if math.isclose(r.metrics[metric], best_value, rel_tol=0, abs_tol=1e-12)
    ]
    return ties[0], [r.name for r in ties]


def check_threshold(
    metrics: dict[str, float], thresholds: dict[str, float]
) -> ThresholdCheck:
    """Compare les métriques (du test) aux seuils minimaux : réussi / échoué."""
    reasons = []
    for name, minimum in thresholds.items():
        value = metrics.get(name)
        if value is None:
            reasons.append(f"{name} : métrique absente (seuil minimal {minimum})")
        elif value < minimum:
            reasons.append(f"{name} = {value:.3f} < seuil minimal {minimum}")
    return ThresholdCheck(passed=not reasons, reasons=reasons)


def load_validation_config(path: str | Path) -> dict:
    """Lit config/validation.toml : métrique de sélection et seuils du test."""
    with open(path, "rb") as handle:
        config = tomllib.load(handle)
    metric = config.get("selection_metric")
    if not metric:
        raise ValueError(f"{path} : selection_metric manquant")
    thresholds = {
        name: float(value) for name, value in config.get("test_thresholds", {}).items()
    }
    unknown = [name for name in (metric, *thresholds) if name not in KNOWN_METRICS]
    if unknown:
        raise ValueError(
            f"{path} : métrique(s) inconnue(s) {unknown} ; "
            f"attendues : {', '.join(KNOWN_METRICS)}"
        )
    return {"selection_metric": metric, "test_thresholds": thresholds}
