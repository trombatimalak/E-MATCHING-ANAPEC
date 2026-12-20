"""Évalue les moteurs sur le jeu de référence HUMAIN (data/annotations/gold_100.csv).

Les 100 paires concernent 86 profils différents (souvent une seule paire par
profil) : on ne peut pas calculer de Top 5 par profil. On mesure donc si le score
du moteur suit la note humaine (0, 1, 2) :
- Spearman      : le score monte-t-il quand la note monte ? (1 = parfait)
- AUC ≥ 1       : le moteur sépare-t-il les offres raisonnables (note 1 ou 2) des
                  mauvaises (0) ? (0,5 = hasard, 1 = parfait)
- AUC = 2       : sépare-t-il les offres pertinentes (2) du reste ? Seulement
                  8 paires notées 2 : chiffre très incertain.
Intervalles de confiance à 95 % par rééchantillonnage (bootstrap) : avec 100
paires, un écart plus petit que l'intervalle n'est pas significatif.

Les labels provisoires (silver) sont évalués comme un « moteur » de référence.
75 paires viennent de l'entraînement (leurs critères ont servi à apprendre les
pondérations, avec d'autres labels), 25 du test : le résultat est aussi donné
sur ces 25 paires.

Option --mlflow (désactivée par défaut, affichage inchangé) : un run MLflow
« gold_100 » par configuration (mêmes chiffres que le tableau), dans
l'expérience ematching-gold du stockage local de scripts/train_and_select.py.

Usage :
  python scripts/evaluate_gold.py                 # sans modèle d'embeddings
  python scripts/evaluate_gold.py --models qwen3-0.6b e5-small
  python scripts/evaluate_gold.py --mlflow        # + suivi MLflow
"""

import argparse
import csv
import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

from ematching.data import PROCESSED_DIR, PROJECT_ROOT
from ematching.features import FORBIDDEN
from ematching.matching.semantic import SemanticEngine, load_weights
from tune_weights import learned_path

GOLD_EXPERIMENT = "ematching-gold"

GOLD = PROJECT_ROOT / "data" / "annotations" / "gold_100.csv"
N_BOOTSTRAP = 1000


def load_gold() -> pd.DataFrame:
    """Paires du jeu humain, avec profil, offre, label humain et label provisoire."""
    with open(GOLD, encoding="utf-8", newline="") as handle:
        gold = {row["pair_id"]: int(row["label"]) for row in csv.DictReader(handle)}
    pairs = pd.read_csv(PROCESSED_DIR / "pairs.csv")
    pairs = pairs[pairs["pair_id"].isin(gold)].copy()
    pairs["gold"] = pairs["pair_id"].map(gold)
    return pairs


def metrics(scores, labels) -> dict[str, float]:
    scores, labels = np.asarray(scores, dtype=float), np.asarray(labels)
    return {
        "spearman": spearmanr(scores, labels).statistic,
        "auc_1": roc_auc_score(labels >= 1, scores),
        "auc_2": roc_auc_score(labels == 2, scores),
    }


def bootstrap(scores, labels, seed: int = 0) -> dict[str, tuple[float, float]]:
    """Intervalle de confiance à 95 % de chaque mesure."""
    rng = np.random.default_rng(seed)
    scores, labels = np.asarray(scores, dtype=float), np.asarray(labels)
    samples = {"spearman": [], "auc_1": [], "auc_2": []}
    for _ in range(N_BOOTSTRAP):
        index = rng.integers(0, len(labels), len(labels))
        if len(set(labels[index] >= 1)) < 2 or len(set(labels[index] == 2)) < 2:
            continue  # tirage sans les deux classes : mesure impossible
        for name, value in metrics(scores[index], labels[index]).items():
            samples[name].append(value)
    return {
        name: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5)))
        for name, v in samples.items()
    }


def engine_scores(engine, pairs, profiles, offers) -> list[float]:
    return [
        engine.score(profiles[p], offers[o]).score
        for p, o in zip(pairs["profile_id"], pairs["offer_id"])
    ]


def gold_run_params(name: str, engine, pairs: pd.DataFrame) -> dict:
    """Paramètres d'un run MLflow gold_100 (configuration évaluée)."""
    params = {
        "configuration": name,
        "dataset": "gold_100",
        "n_pairs": len(pairs),
        "n_test_pairs": int((pairs["split"] == "test").sum()),
        "n_bootstrap": N_BOOTSTRAP,
    }
    if engine is not None:
        params.update(
            {
                "model": getattr(engine.encoder, "name", "none"),
                "weights": json.dumps(engine.weights, sort_keys=True),
                "context_strength": engine.context_strength,
                "skill_threshold": engine.skill_threshold,
            }
        )
    return params


def gold_run_metrics(m: dict, ci: dict, test_rho: float) -> dict:
    """Mesures du tableau (noms acceptés par MLflow : ni « ≥ » ni « = »)."""
    names = {"spearman": "spearman", "auc_1": "auc_ge_1", "auc_2": "auc_eq_2"}
    metrics = {"spearman_test": test_rho}
    for key, name in names.items():
        metrics[name] = m[key]
        metrics[f"{name}_ci95_low"], metrics[f"{name}_ci95_high"] = ci[key]
    return {name: float(value) for name, value in metrics.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description="Évaluation sur gold_100")
    parser.add_argument("--models", nargs="*", default=[], help="modèles d'embeddings")
    parser.add_argument(
        "--context-strength",
        type=float,
        help="force du contexte (par défaut : config/business_rules.toml)",
    )
    parser.add_argument(
        "--mlflow",
        action="store_true",
        help="enregistre un run MLflow gold_100 par configuration",
    )
    parser.add_argument("--tracking-uri", help="défaut : sqlite:///mlflow.db")
    parser.add_argument("--experiment-name", default=GOLD_EXPERIMENT)
    args = parser.parse_args()
    tracker = None
    if args.mlflow:
        from train_and_select import DEFAULT_TRACKING_URI, MlflowTracker, git_state

        uri = args.tracking_uri or DEFAULT_TRACKING_URI
        artifacts = None if args.tracking_uri else PROJECT_ROOT / "mlruns"
        tracker = MlflowTracker(uri, args.experiment_name, artifacts)
        commit = str(git_state()["commit"])

    pairs = load_gold()
    drop = {"columns": list(FORBIDDEN), "errors": "ignore"}
    profiles = pd.read_csv(PROCESSED_DIR / "profiles.csv").drop(**drop)
    offers = pd.read_csv(PROCESSED_DIR / "offers.csv").drop(**drop)
    profiles = profiles.set_index("profile_id", drop=False).to_dict("index")
    offers = offers.set_index("offer_id", drop=False).to_dict("index")

    strength = args.context_strength
    configs = [
        ("labels provisoires", None),
        ("recouvrement", SemanticEngine(weights={"skills": 1.0}, context_strength=0)),
        ("règles sans contexte", SemanticEngine(context_strength=0)),
        ("règles + contexte", SemanticEngine(context_strength=strength)),
    ]
    for name in args.models:
        from ematching.embeddings import SentenceEncoder

        encoder = SentenceEncoder(name)
        weight_sets = [("a priori", load_weights())]
        if learned_path(name).exists():
            weight_sets.append(("appris", load_weights(learned_path(name))))
        for label, weights in weight_sets:
            configs.append(
                (
                    f"{name} {label}",
                    SemanticEngine(encoder, weights=weights, context_strength=0),
                )
            )
            configs.append(
                (
                    f"{name} {label} + contexte",
                    SemanticEngine(encoder, weights=weights, context_strength=strength),
                )
            )

    labels = pairs["gold"].to_numpy()
    test = (pairs["split"] == "test").to_numpy()
    print(
        f"{len(pairs)} paires humaines : {np.bincount(labels).tolist()} (notes 0/1/2)"
        f" ; {test.sum()} paires de test\n"
    )
    header = f"{'configuration':30} {'Spearman [IC 95 %]':>24} {'AUC≥1 [IC 95 %]':>22}"
    print(f"{header} {'AUC=2':>6} {'Spearman test':>14}")
    for name, engine in configs:
        if engine is None:
            scores = pairs["silver_label"].to_numpy(dtype=float)
        else:
            scores = np.array(engine_scores(engine, pairs, profiles, offers))
        m, ci = metrics(scores, labels), bootstrap(scores, labels)
        test_rho = spearmanr(scores[test], labels[test]).statistic
        print(
            f"{name:30} {m['spearman']:6.3f} [{ci['spearman'][0]:.2f} ; {ci['spearman'][1]:.2f}]"
            f"   {m['auc_1']:6.3f} [{ci['auc_1'][0]:.2f} ; {ci['auc_1'][1]:.2f}]"
            f" {m['auc_2']:6.3f} {test_rho:14.3f}"
        )
        if tracker is not None:
            tracker.log_run(
                "gold_100",
                gold_run_params(name, engine, pairs),
                gold_run_metrics(m, ci, test_rho),
                tags={"evaluation": "gold_100", "git_commit": commit},
            )


if __name__ == "__main__":
    main()
