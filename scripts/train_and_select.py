"""Entraîne, compare sur la VALIDATION, retient une configuration, la teste UNE fois.

Étapes :
1. configurations comparées (ordre de déclaration = ordre de départage) :
   - recouvrement (part des compétences requises identiques) ;
   - pour chaque modèle de --models (« none » = règles sans embeddings) :
     pondérations a priori (config/matching.toml) puis apprises ;
   toutes à la force de contexte α de PRODUCTION (config/business_rules.toml).
   α est une décision métier : les labels provisoires ignorent le contexte
   (ville, contrat, niveau), donc une sélection sur α choisirait toujours α = 0
   par construction. Les valeurs de --context-strengths donnent des runs
   « informative » (tag MLflow), affichés mais JAMAIS retenus ;
   les pondérations apprises le sont sur les paires train de pairs.csv, SANS
   les profils de validation (pas de fuite) ; config/matching_learned_*.toml
   n'est jamais écrasé ;
2. chaque configuration est évaluée sur data/processed/val_grid.csv (un run
   MLflow par configuration) ;
3. la meilleure valeur de la métrique de config/validation.toml est retenue ;
4. seule cette configuration est évaluée sur test_grid.csv (run « final_test ») ;
5. comparaison aux seuils minimaux du test ;
6. sauvegarde dans models/ : selected_config.json, metrics.json et
   selected_weights.toml (aussi enregistrés comme artefacts MLflow).

Codes de sortie (alignés sur performance/check_results.py) :
  0 = seuils du test atteints ;
  1 = au moins un seuil du test non atteint ;
  2 = configuration ou grille invalide ou introuvable (rien n'est évalué).

La configuration retenue n'est PAS adoptée automatiquement : config/matching.toml,
le Recommender et l'API restent inchangés (décision d'équipe).
Les scores sont des indices de correspondance mesurés avec des labels
provisoires, pas des probabilités d'embauche.

Usage :
  python scripts/build_validation_grid.py        # une fois (crée val_grid.csv)
  python scripts/train_and_select.py --models none
  python scripts/train_and_select.py --models none qwen3-0.6b \
      --output-dir reports/qwen3 --experiment-name ematching-selection-qwen3
  python scripts/train_and_select.py --context-strengths 0   # + runs informatifs
  python scripts/train_and_select.py --no-mlflow --output-dir /tmp/selection
  mlflow ui --backend-store-uri sqlite:///mlflow.db
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ematching.data import PROCESSED_DIR, PROJECT_ROOT
from ematching.evaluation import K
from ematching.matching.ml_ranker import save_weights
from ematching.matching.semantic import (
    BUSINESS_RULES,
    SemanticEngine,
    load_context_rules,
    load_weights,
)
from ematching.model_selection import (
    ConfigResult,
    check_threshold,
    drop_forbidden,
    evaluate_engine,
    learn_relevance_weights,
    load_grid,
    load_validation_config,
    max_precision_at_k,
    select_best,
)

EXIT_OK, EXIT_THRESHOLD, EXIT_INVALID = 0, 1, 2
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "validation.toml"
DEFAULT_VAL_GRID = PROCESSED_DIR / "val_grid.csv"
DEFAULT_TEST_GRID = PROCESSED_DIR / "test_grid.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "models"
DEFAULT_TRACKING_URI = f"sqlite:///{(PROJECT_ROOT / 'mlflow.db').as_posix()}"
DEFAULT_ARTIFACTS = PROJECT_ROOT / "mlruns"
DEFAULT_EXPERIMENT = "ematching-selection"
ALPHA_SOURCE = BUSINESS_RULES.relative_to(PROJECT_ROOT).as_posix()
MAX_PRECISION = f"max_P@{K}"


@dataclass(frozen=True)
class Candidate:
    """Une configuration du moteur à comparer."""

    name: str
    engine: str  # recouvrement, règles ou hybride
    model: str  # « none » ou nom du modèle d'embeddings
    weights_kind: str  # recouvrement, a priori ou appris
    weights: dict
    context_strength: float
    informative: bool = False  # True : affichée, jamais retenue


class NullTracker:
    """Suivi désactivé (--no-mlflow) : n'enregistre rien."""

    def log_run(self, run_name, params, metrics, tags=None, dicts=None, files=()):
        return None


class MlflowTracker:
    """Un run MLflow par appel à log_run. MLflow est importé ici seulement."""

    def __init__(self, tracking_uri: str, experiment: str, artifact_root=None):
        os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
        import mlflow

        self.mlflow = mlflow
        mlflow.set_tracking_uri(tracking_uri)
        if mlflow.get_experiment_by_name(experiment) is None:
            location = Path(artifact_root).as_uri() if artifact_root else None
            mlflow.create_experiment(experiment, artifact_location=location)
        mlflow.set_experiment(experiment)

    def log_run(self, run_name, params, metrics, tags=None, dicts=None, files=()):
        with self.mlflow.start_run(run_name=run_name) as run:
            self.mlflow.set_tags(tags or {})
            self.mlflow.log_params(params)
            self.mlflow.log_metrics(
                {mlflow_name(name): value for name, value in metrics.items()}
            )
            for artifact_name, content in (dicts or {}).items():
                self.mlflow.log_dict(content, artifact_name)
            for path in files:
                self.mlflow.log_artifact(str(path))
            return run.info.run_id


def mlflow_name(metric: str) -> str:
    """MLflow refuse « @ » dans les noms de métriques : P@5 -> P_at_5."""
    return metric.replace("@", "_at_")


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sélection de configuration")
    parser.add_argument(
        "--models",
        nargs="+",
        default=["none"],
        help="« none » (règles sans embeddings), qwen3-0.6b, e5-small…",
    )
    parser.add_argument(
        "--context-strengths",
        nargs="+",
        type=float,
        default=[],
        help=(
            "forces de contexte α supplémentaires, à titre d'information "
            "seulement (jamais retenues) ; α de production : "
            f"{ALPHA_SOURCE}"
        ),
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--val-grid", type=Path, default=DEFAULT_VAL_GRID)
    parser.add_argument("--test-grid", type=Path, default=DEFAULT_TEST_GRID)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--tracking-uri", default=DEFAULT_TRACKING_URI)
    parser.add_argument("--experiment-name", default=DEFAULT_EXPERIMENT)
    parser.add_argument(
        "--no-mlflow", action="store_true", help="n'utilise pas MLflow (non installé)"
    )
    return parser.parse_args(argv)


def load_encoder(model: str):
    """None pour « none » ; sinon le modèle d'embeddings (PyTorch requis)."""
    if model.lower() == "none":
        return None
    from ematching.embeddings import SentenceEncoder

    return SentenceEncoder(model)


def build_engine(candidate: Candidate, encoder) -> SemanticEngine:
    return SemanticEngine(
        encoder,
        weights=candidate.weights,
        context_strength=candidate.context_strength,
    )


def candidates_for_model(
    model: str, prior: dict, learned: dict, alpha: float, informative: bool
) -> list[Candidate]:
    """Pondérations a priori puis apprises, pour un modèle et une force α."""
    engine = "règles" if model.lower() == "none" else "hybride"
    label = "règles" if engine == "règles" else f"hybride {model}"
    return [
        Candidate(
            f"{label} {kind} alpha={alpha:g}",
            engine,
            model,
            kind,
            weights,
            alpha,
            informative,
        )
        for kind, weights in (("a priori", prior), ("appris", learned))
    ]


def run_params(candidate: Candidate, engine: SemanticEngine, metric: str) -> dict:
    params = {
        "config_name": candidate.name,
        "engine": candidate.engine,
        "model": candidate.model,
        "weights_kind": candidate.weights_kind,
        "weights": json.dumps(candidate.weights, sort_keys=True),
        "context_strength": candidate.context_strength,
        "context_strength_source": (
            "--context-strengths" if candidate.informative else ALPHA_SOURCE
        ),
        "informative": candidate.informative,
        "skill_threshold": engine.skill_threshold,
        "selection_metric": metric,
    }
    params.update({f"w_{name}": value for name, value in candidate.weights.items()})
    return params


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git_state() -> dict:
    """Commit courant et présence de modifications non commitées (ou None)."""

    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=PROJECT_ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()

    try:
        return {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "-s"))}
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "dirty": None}


def print_table(results: list[ConfigResult]) -> None:
    print(
        f"{'configuration':36} {'P@5':>6} {'R@5':>6} {'MRR':>6} {'NDCG@5':>7}"
        f" {'s/profil':>9}  rôle"
    )
    for result in results:
        m = result.metrics
        role = "info" if result.params["informative"] else "sélection"
        print(
            f"{result.name:36} {m['P@5']:6.3f} {m['R@5']:6.3f} {m['MRR']:6.3f}"
            f" {m['NDCG@5']:7.3f} {result.seconds_per_profile:9.3f}  {role}"
        )


def load_inputs(val_path: Path, test_path: Path) -> dict:
    """Grilles de validation et de test, paires d'entraînement, profils, offres.

    Lève OSError ou ValueError si un fichier manque ou si une grille est
    invalide (voir model_selection.validate_grid), ou si validation et test
    partagent des profils ou des offres."""
    if not Path(val_path).exists():
        raise FileNotFoundError(
            f"{val_path} introuvable : lancer scripts/build_validation_grid.py"
        )
    profiles_raw = pd.read_csv(PROCESSED_DIR / "profiles.csv")
    offers_raw = pd.read_csv(PROCESSED_DIR / "offers.csv")
    val_table, test_table = pd.read_csv(val_path), pd.read_csv(test_path)
    try:
        validation = load_grid(val_table, profiles_raw, offers_raw)
    except ValueError as error:
        raise ValueError(f"grille de validation {val_path} : {error}") from error
    try:
        test = load_grid(test_table, profiles_raw, offers_raw)
    except ValueError as error:
        raise ValueError(f"grille de test {test_path} : {error}") from error
    for column in ("profile_id", "offer_id"):
        if set(val_table[column]) & set(test_table[column]):
            raise ValueError(f"validation et test partagent des {column}")
    pairs = pd.read_csv(PROCESSED_DIR / "pairs.csv")
    profiles = drop_forbidden(profiles_raw).set_index("profile_id", drop=False)
    offers = drop_forbidden(offers_raw).set_index("offer_id", drop=False)
    return {
        "validation": validation,
        "test": test,
        "val_ids": set(val_table["profile_id"]),
        "train_pairs": pairs[pairs["split"] == "train"],
        "profiles": profiles.to_dict("index"),
        "offers": offers.to_dict("index"),
        "paths": (Path(val_path), Path(test_path), PROCESSED_DIR / "pairs.csv"),
    }


def main(argv=None, tracker=None) -> int:
    args = parse_args(argv)
    # Code 2 : configuration ou grille invalide, avant toute évaluation ou run.
    try:
        settings = load_validation_config(args.config)
        data = load_inputs(args.val_grid, args.test_grid)
    except (OSError, ValueError, KeyError) as error:
        print(f"ERREUR : {error}", file=sys.stderr)
        return EXIT_INVALID
    metric, thresholds = settings["selection_metric"], settings["test_thresholds"]
    validation, test, val_ids = data["validation"], data["test"], data["val_ids"]
    train_pairs, profiles, offers = (
        data["train_pairs"],
        data["profiles"],
        data["offers"],
    )
    val_path, test_path, pairs_path = data["paths"]
    if tracker is None:
        tracker = (
            NullTracker()
            if args.no_mlflow
            else MlflowTracker(
                args.tracking_uri,
                args.experiment_name,
                (
                    DEFAULT_ARTIFACTS
                    if args.tracking_uri == DEFAULT_TRACKING_URI
                    else None
                ),
            )
        )
    git = git_state()

    val_ceiling = max_precision_at_k(
        validation.profiles, validation.offers, validation.labels
    )
    print(
        f"Validation : {len(validation.profiles)} profils x "
        f"{len(validation.offers)} offres ; P@5 maximale possible = {val_ceiling:.3f}"
    )

    # 1. Configurations (l'ordre de déclaration sert à départager les égalités).
    # α de production pour la sélection ; autres valeurs : informatives.
    _, alpha = load_context_rules()
    extra = [a for a in dict.fromkeys(args.context_strengths) if a != alpha]
    print(f"α de production = {alpha:g} ({ALPHA_SOURCE})", end="")
    print(f" ; α informatifs : {extra}" if extra else "")
    prior = load_weights()
    encoders, learned_weights, training = {"none": None}, {}, {}
    for model in args.models:
        encoders[model] = load_encoder(model)  # chargé une seule fois par modèle
        learned = learn_relevance_weights(
            SemanticEngine(encoders[model]),
            train_pairs,
            profiles,
            offers,
            excluded_profiles=val_ids,
        )
        learned_weights[model] = learned["weights"]
        training[model] = {
            "n_pairs": learned["n_pairs"],
            "n_excluded_validation_pairs": learned["n_excluded"],
            "coefficients": learned["coefficients"],
        }
        print(
            f"Poids appris ({model}) sur {learned['n_pairs']} paires train "
            f"({learned['n_excluded']} paires de profils de validation exclues)"
        )
    candidates = []
    for strength, informative in [(alpha, False)] + [(a, True) for a in extra]:
        candidates.append(
            Candidate(
                f"recouvrement alpha={strength:g}",
                "recouvrement",
                "none",
                "recouvrement",
                {"skills": 1.0},
                strength,
                informative,
            )
        )
        for model in args.models:
            candidates += candidates_for_model(
                model, prior, learned_weights[model], strength, informative
            )

    # 2. Évaluation de chaque configuration sur la VALIDATION.
    results = []
    for candidate in candidates:
        engine = build_engine(candidate, encoders[candidate.model])
        scores, seconds = evaluate_engine(
            engine, validation.profiles, validation.offers, validation.labels
        )
        params = run_params(candidate, engine, metric)
        result = ConfigResult(candidate.name, params, scores, seconds)
        results.append(result)
        tracker.log_run(
            candidate.name,
            {**params, "split": "validation"},
            {**scores, "seconds_per_profile": seconds, MAX_PRECISION: val_ceiling},
            tags={
                "split": "validation",
                "informative": str(candidate.informative).lower(),
                "model": candidate.model,
                "models_compared": " ".join(args.models),
                "git_commit": str(git["commit"]),
            },
            dicts={"weights.json": candidate.weights},
        )
    print()
    print_table(results)

    # 3. Sélection sur la validation, parmi les configurations à l'α de
    # production uniquement (les runs informatifs ne participent jamais).
    eligible = [r for r in results if not r.params["informative"]]
    best, ties = select_best(eligible, metric)
    chosen = candidates[results.index(best)]
    print(f"\nConfiguration retenue ({metric} validation) : {best.name}")
    if len(ties) > 1:
        print(
            f"  égalité sur {metric} entre : {', '.join(ties)} -> départage par "
            "l'ordre de déclaration, la première est retenue"
        )

    # 4. Évaluation UNIQUE de la configuration retenue sur le TEST.
    engine = build_engine(chosen, encoders[chosen.model])
    test_scores, test_seconds = evaluate_engine(
        engine, test.profiles, test.offers, test.labels
    )
    test_ceiling = max_precision_at_k(test.profiles, test.offers, test.labels)
    check = check_threshold(test_scores, thresholds)
    print(
        f"\nTest ({len(test.profiles)} profils x {len(test.offers)} offres, "
        f"P@5 maximale possible = {test_ceiling:.3f}) : "
        + ", ".join(f"{name} {value:.3f}" for name, value in test_scores.items())
    )

    # 6. Sauvegarde des preuves.
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    weights_file = output / "selected_weights.toml"
    if chosen.weights_kind == "appris":
        title = (
            "Pondérations APPRISES retenues par scripts/train_and_select.py "
            "(train sans validation) — ne pas modifier à la main."
        )
    else:
        title = (
            f"Pondérations « {chosen.weights_kind} » retenues par "
            "scripts/train_and_select.py (normalisées) — ne pas modifier à la main."
        )
    save_weights(
        chosen.weights,
        weights_file,
        f"Configuration {chosen.name} ; adoption en production : décision d'équipe.",
        title=title,
    )
    validation_summary = {
        "metrics": best.metrics,
        "seconds_per_profile": best.seconds_per_profile,
        MAX_PRECISION: val_ceiling,
        "n_profiles": len(validation.profiles),
        "n_offers": len(validation.offers),
    }
    test_summary = {
        "metrics": test_scores,
        "seconds_per_profile": test_seconds,
        MAX_PRECISION: test_ceiling,
        "n_profiles": len(test.profiles),
        "n_offers": len(test.offers),
    }
    selected = {
        "name": chosen.name,
        "engine": chosen.engine,
        "model": chosen.model,
        "weights_kind": chosen.weights_kind,
        "weights": chosen.weights,
        "context_strength": chosen.context_strength,
        "context_strength_source": ALPHA_SOURCE,
        "informative_context_strengths": extra,
        "context_weights": engine.context_weights,
        "skill_threshold": engine.skill_threshold,
        "weights_file": weights_file.name,
        "selection_metric": metric,
        "tie_break": "ordre de déclaration des configurations",
        "ties": ties,
        "validation": validation_summary,
        "test": test_summary,
        "test_thresholds": thresholds,
        "threshold_passed": check.passed,
        "threshold_reasons": check.reasons,
        "training": (
            training.get(chosen.model) if chosen.weights_kind == "appris" else None
        ),
        "data_sha256": {
            path.name: file_sha256(path) for path in (val_path, test_path, pairs_path)
        },
        "git_commit": git["commit"],
        "git_dirty": git["dirty"],
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": (
            "proposition : non adoptée automatiquement (config/matching.toml, "
            "Recommender et API inchangés) ; seuil retenu par l'équipe"
        ),
        "note": "indice de correspondance mesuré sur labels provisoires, "
        "pas une probabilité d'embauche",
    }
    metrics_report = {
        "selection_metric": metric,
        "validation": [
            {
                "name": r.name,
                "informative": r.params["informative"],
                "params": r.params,
                "metrics": r.metrics,
                "seconds_per_profile": r.seconds_per_profile,
            }
            for r in results
        ],
        f"validation_{MAX_PRECISION}": val_ceiling,
        "training": training,
        "selected": best.name,
        "ties": ties,
        "test": test_summary,
        "test_thresholds": thresholds,
        "threshold_passed": check.passed,
        "threshold_reasons": check.reasons,
    }
    files = {
        output / "selected_config.json": selected,
        output / "metrics.json": metrics_report,
    }
    for path, content in files.items():
        path.write_text(
            json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    tracker.log_run(
        "final_test",
        {**run_params(chosen, engine, metric), "split": "test"},
        {
            **test_scores,
            "seconds_per_profile": test_seconds,
            MAX_PRECISION: test_ceiling,
            "threshold_passed": float(check.passed),
        },
        tags={
            "split": "test",
            "informative": "false",
            "model": chosen.model,
            "models_compared": " ".join(args.models),
            "output_dir": str(output),
            "git_commit": str(git["commit"]),
        },
        files=[*files, weights_file],
    )
    print(
        f"Sauvegardé dans {output} : {', '.join(p.name for p in [*files, weights_file])}"
    )

    # 5. Seuils minimaux du test.
    if not check.passed:
        print("\nÉCHEC : seuil(s) minimal(aux) non atteint(s) sur le test :")
        for reason in check.reasons:
            print(f"  - {reason}")
        return EXIT_THRESHOLD
    print(
        "\nSUCCÈS : seuils du test atteints ("
        + ", ".join(f"{name} >= {value}" for name, value in thresholds.items())
        + ")"
    )
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
