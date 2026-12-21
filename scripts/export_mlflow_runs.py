"""Exporte les runs MLflow du projet dans un CSV lisible sans « mlflow ui ».

Expériences exportées par défaut : ematching-selection (référence none),
ematching-selection-qwen3 (comparaison none / Qwen3) et ematching-gold
(évaluation humaine gold_100). Une ligne par run : nom, expérience, paramètres
clés, métriques, tags informative / model / split. Les valeurs sont celles
enregistrées par scripts/train_and_select.py et scripts/evaluate_gold.py ;
rien n'est recalculé.

Usage :
  python scripts/export_mlflow_runs.py
  python scripts/export_mlflow_runs.py --output reports/mlflow_runs.csv
"""

import argparse
import os
import sys
from pathlib import Path

import pandas as pd

from ematching.data import PROJECT_ROOT

DEFAULT_TRACKING_URI = f"sqlite:///{(PROJECT_ROOT / 'mlflow.db').as_posix()}"
DEFAULT_OUTPUT = PROJECT_ROOT / "reports" / "mlflow_runs.csv"
EXPERIMENTS = ["ematching-selection", "ematching-selection-qwen3", "ematching-gold"]

TAGS = ["informative", "model", "split", "evaluation", "git_commit"]
PARAMS = [
    "config_name",
    "configuration",
    "engine",
    "model",
    "weights_kind",
    "context_strength",
    "context_strength_source",
    "skill_threshold",
    "selection_metric",
    "weights",
]
METRICS = [
    "P_at_5",
    "R_at_5",
    "MRR",
    "NDCG_at_5",
    "max_P_at_5",
    "seconds_per_profile",
    "threshold_passed",
    "spearman",
    "spearman_ci95_low",
    "spearman_ci95_high",
    "auc_ge_1",
    "auc_ge_1_ci95_low",
    "auc_ge_1_ci95_high",
    "auc_eq_2",
    "auc_eq_2_ci95_low",
    "auc_eq_2_ci95_high",
    "spearman_test",
]


def runs_table(runs: pd.DataFrame, experiment: str) -> pd.DataFrame:
    """Tableau d'export à partir du résultat de mlflow.search_runs."""
    table = pd.DataFrame(
        {
            "experiment": experiment,
            "run_name": runs.get("tags.mlflow.runName"),
            "start_time": runs.get("start_time"),
            "run_id": runs.get("run_id"),
        }
    )
    for prefix, names in (("tags", TAGS), ("params", PARAMS), ("metrics", METRICS)):
        for name in names:
            column = f"{prefix}.{name}"
            table[name if prefix != "tags" else f"tag_{name}"] = runs.get(column)
    return table.dropna(axis="columns", how="all")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Export des runs MLflow en CSV")
    parser.add_argument("--tracking-uri", default=DEFAULT_TRACKING_URI)
    parser.add_argument("--experiments", nargs="+", default=EXPERIMENTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)

    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    import mlflow

    mlflow.set_tracking_uri(args.tracking_uri)
    tables = []
    for name in args.experiments:
        if mlflow.get_experiment_by_name(name) is None:
            print(f"ERREUR : expérience MLflow {name!r} introuvable", file=sys.stderr)
            return 2
        runs = mlflow.search_runs(
            experiment_names=[name], order_by=["attributes.start_time ASC"]
        )
        tables.append(runs_table(runs, name))
        print(f"{name} : {len(runs)} runs")
    export = pd.concat(tables, ignore_index=True)
    ordered = [c for c in ["experiment", "run_name", *export.columns] if c in export]
    export = export[list(dict.fromkeys(ordered))]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    export.to_csv(args.output, index=False)
    print(f"{len(export)} runs exportés dans {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
