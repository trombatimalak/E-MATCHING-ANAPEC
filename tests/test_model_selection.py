"""Sélection de configuration (ematching.model_selection, train_and_select.py).

Sans Qwen, sans PyTorch, sans réseau et sans MLflow : le suivi est un faux
tracker injecté dans main(argv, tracker) ; toutes les sorties vont dans tmp_path
(jamais dans models/ ni mlflow.db). Les exécutions de main utilisent le mode
« none » (règles sans embeddings) sur les vraies grilles du dépôt.
"""

import json
import sys

import pandas as pd
import pytest

from ematching.data import PROCESSED_DIR, PROJECT_ROOT
from ematching.matching.base import MatchResult
from ematching.matching.semantic import load_context_rules
from ematching.model_selection import (
    ConfigResult,
    check_threshold,
    learn_relevance_weights,
    load_validation_config,
    select_best,
    validate_grid,
)

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
import build_validation_grid  # noqa: E402
import train_and_select  # noqa: E402


class FakeTracker:
    """Remplace MLflow : garde les runs en mémoire."""

    def __init__(self):
        self.runs = []

    def log_run(self, run_name, params, metrics, tags=None, dicts=None, files=()):
        self.runs.append(
            {
                "name": run_name,
                "params": params,
                "metrics": metrics,
                "tags": tags or {},
                "files": [str(path) for path in files],
            }
        )


def write_config(path, threshold):
    path.write_text(
        'selection_metric = "NDCG@5"\n[test_thresholds]\n' f'"NDCG@5" = {threshold}\n',
        encoding="utf-8",
    )
    return path


def result(name, ndcg):
    return ConfigResult(name, {}, {"NDCG@5": ndcg, "P@5": 1 - ndcg}, 0.0)


@pytest.fixture(scope="module")
def selection_run(tmp_path_factory):
    """Une exécution réussie de main (seuil atteignable + run informatif α=0)."""
    tmp = tmp_path_factory.mktemp("selection")
    tracker = FakeTracker()
    code = train_and_select.main(
        [
            "--models",
            "none",
            "--context-strengths",
            "0",
            "--config",
            str(write_config(tmp / "validation.toml", 0.5)),
            "--output-dir",
            str(tmp / "models"),
        ],
        tracker=tracker,
    )
    return code, tracker, tmp / "models"


# 1. select_best
def test_select_best_takes_the_maximum_of_the_configured_metric():
    results = [result("a", 0.6), result("b", 0.8), result("c", 0.7)]
    best, ties = select_best(results, "NDCG@5")
    assert best.name == "b"
    assert ties == ["b"]
    best, _ = select_best(results, "P@5")  # autre métrique, autre choix
    assert best.name == "a"


def test_select_best_breaks_ties_by_declaration_order():
    results = [result("a", 0.6), result("b", 0.8), result("c", 0.8)]
    best, ties = select_best(results, "NDCG@5")
    assert best.name == "b"
    assert ties == ["b", "c"]
    best, _ = select_best(list(reversed(results)), "NDCG@5")
    assert best.name == "c"


def test_select_best_rejects_empty_or_missing_metric():
    with pytest.raises(ValueError):
        select_best([], "NDCG@5")
    with pytest.raises(KeyError):
        select_best([result("a", 0.5)], "MRR")


# 2. check_threshold
def test_check_threshold_passes_above_and_fails_below():
    assert check_threshold({"NDCG@5": 0.66}, {"NDCG@5": 0.60}).passed
    assert check_threshold({"NDCG@5": 0.60}, {"NDCG@5": 0.60}).passed  # minimum
    check = check_threshold({"NDCG@5": 0.55}, {"NDCG@5": 0.60})
    assert not check.passed
    assert "NDCG@5" in check.reasons[0]
    assert "0.6" in check.reasons[0]


def test_check_threshold_fails_on_missing_metric():
    check = check_threshold({"P@5": 0.9}, {"NDCG@5": 0.60})
    assert not check.passed
    assert "absente" in check.reasons[0]


# 3. load_validation_config
def test_load_validation_config_reads_the_project_file():
    config = load_validation_config(PROJECT_ROOT / "config" / "validation.toml")
    assert config["selection_metric"] == "NDCG@5"
    assert config["test_thresholds"] == {"NDCG@5": 0.60}


@pytest.mark.parametrize(
    "content",
    [
        'selection_metric = "F1"\n',
        'selection_metric = "NDCG@5"\n[test_thresholds]\n"accuracy" = 0.5\n',
        "[test_thresholds]\n",
    ],
)
def test_load_validation_config_rejects_unknown_metric(tmp_path, content):
    path = tmp_path / "validation.toml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        load_validation_config(path)


# 4. Code de sortie
def test_main_returns_0_with_a_reachable_threshold(selection_run):
    code, _, _ = selection_run
    assert code == 0


def test_main_returns_1_with_an_impossible_threshold(tmp_path, capsys):
    code = train_and_select.main(
        [
            "--models",
            "none",
            "--config",
            str(write_config(tmp_path / "validation.toml", 0.99)),
            "--output-dir",
            str(tmp_path / "models"),
        ],
        tracker=FakeTracker(),
    )
    assert code == 1
    assert "ÉCHEC" in capsys.readouterr().out
    selected = json.loads(
        (tmp_path / "models" / "selected_config.json").read_text(encoding="utf-8")
    )
    assert selected["threshold_passed"] is False
    assert selected["threshold_reasons"]


# 4 bis. Code 2 : configuration ou grille invalide ou introuvable
def run_main(tmp_path, *extra, tracker=None):
    argv = [
        "--models",
        "none",
        "--output-dir",
        str(tmp_path / "models"),
        *extra,
    ]
    if not any(arg == "--config" for arg in extra):
        argv += ["--config", str(write_config(tmp_path / "validation.toml", 0.5))]
    return train_and_select.main(argv, tracker=tracker or FakeTracker())


def write_bad_grid(tmp_path, transform):
    grid = transform(pd.read_csv(PROCESSED_DIR / "val_grid.csv"))
    path = tmp_path / "bad_grid.csv"
    grid.to_csv(path, index=False)
    return path


@pytest.mark.parametrize(
    "case",
    [
        "config absente",
        "métrique inconnue",
        "TOML invalide",
        "grille absente",
        "grille incomplète",
        "label invalide",
        "colonne manquante",
        "validation = test",
    ],
)
def test_main_returns_2_on_invalid_config_or_grid(tmp_path, capsys, case):
    bad_config = tmp_path / "bad.toml"
    if case == "config absente":
        extra = ["--config", str(tmp_path / "absent.toml")]
    elif case == "métrique inconnue":
        bad_config.write_text('selection_metric = "F1"\n', encoding="utf-8")
        extra = ["--config", str(bad_config)]
    elif case == "TOML invalide":
        bad_config.write_text("selection_metric = \n", encoding="utf-8")
        extra = ["--config", str(bad_config)]
    elif case == "grille absente":
        extra = ["--val-grid", str(tmp_path / "absent.csv")]
    elif case == "grille incomplète":
        extra = ["--val-grid", str(write_bad_grid(tmp_path, lambda g: g.iloc[1:]))]
    elif case == "label invalide":
        extra = [
            "--val-grid",
            str(write_bad_grid(tmp_path, lambda g: g.assign(silver_label=3))),
        ]
    elif case == "colonne manquante":
        extra = [
            "--val-grid",
            str(write_bad_grid(tmp_path, lambda g: g.drop(columns="silver_label"))),
        ]
    else:
        extra = ["--val-grid", str(PROCESSED_DIR / "test_grid.csv")]
    tracker = FakeTracker()
    assert run_main(tmp_path, *extra, tracker=tracker) == 2
    assert "ERREUR" in capsys.readouterr().err
    assert tracker.runs == []  # rien n'est évalué ni enregistré
    assert not (tmp_path / "models").exists()


def test_validate_grid_accepts_the_project_grids():
    profiles = pd.read_csv(PROCESSED_DIR / "profiles.csv")
    offers = pd.read_csv(PROCESSED_DIR / "offers.csv")
    for name in ("val_grid.csv", "test_grid.csv"):
        validate_grid(pd.read_csv(PROCESSED_DIR / name), profiles, offers)


def test_validate_grid_rejects_duplicates_and_unknown_ids():
    profiles = pd.DataFrame({"profile_id": ["P1"]})
    offers = pd.DataFrame({"offer_id": ["O1"]})
    duplicated = pd.DataFrame(
        {"profile_id": ["P1", "P1"], "offer_id": ["O1", "O1"], "silver_label": [0, 0]}
    )
    with pytest.raises(ValueError, match="double"):
        validate_grid(duplicated, profiles, offers)
    unknown = pd.DataFrame(
        {"profile_id": ["P9"], "offer_id": ["O1"], "silver_label": [2]}
    )
    with pytest.raises(ValueError, match="inconnus"):
        validate_grid(unknown, profiles, offers)


# 5. Un seul run final_test, sur la configuration retenue
def test_tracker_receives_one_final_test_on_the_selected_config(selection_run):
    _, tracker, output = selection_run
    finals = [run for run in tracker.runs if run["name"] == "final_test"]
    assert len(finals) == 1
    selected = json.loads((output / "selected_config.json").read_text(encoding="utf-8"))
    final = finals[0]
    assert final["params"]["config_name"] == selected["name"]
    assert final["params"]["split"] == "test"
    assert final["tags"]["split"] == "test"
    names = {path.replace("\\", "/").rsplit("/", 1)[-1] for path in final["files"]}
    assert names == {"selected_config.json", "metrics.json", "selected_weights.toml"}
    validation_runs = [r for r in tracker.runs if r["name"] != "final_test"]
    assert all(r["params"]["split"] == "validation" for r in validation_runs)
    assert all("max_P@5" in r["metrics"] for r in tracker.runs)


# 6. Les runs informatifs ne sont jamais retenus
def test_informative_runs_are_never_selected(selection_run):
    _, tracker, output = selection_run
    _, production_alpha = load_context_rules()
    validation_runs = [r for r in tracker.runs if r["name"] != "final_test"]
    informative = [r for r in validation_runs if r["tags"]["informative"] == "true"]
    eligible = [r for r in validation_runs if r["tags"]["informative"] == "false"]
    assert informative
    assert eligible
    assert all(r["params"]["context_strength"] == 0 for r in informative)
    assert all(r["params"]["context_strength"] == production_alpha for r in eligible)

    selected = json.loads((output / "selected_config.json").read_text(encoding="utf-8"))
    assert selected["context_strength"] == production_alpha
    assert selected["name"] not in {r["name"] for r in informative}
    # Même si un run informatif a une meilleure NDCG@5, il n'est pas choisi.
    best_eligible = max(r["metrics"]["NDCG@5"] for r in eligible)
    assert selected["validation"]["metrics"]["NDCG@5"] == best_eligible


# 7. Contenu de selected_config.json
def test_selected_config_contains_expected_fields(selection_run):
    _, _, output = selection_run
    selected = json.loads((output / "selected_config.json").read_text(encoding="utf-8"))
    expected = {
        "name",
        "engine",
        "model",
        "weights_kind",
        "weights",
        "context_strength",
        "context_strength_source",
        "selection_metric",
        "ties",
        "validation",
        "test",
        "test_thresholds",
        "threshold_passed",
        "git_commit",
        "date",
        "weights_file",
        "data_sha256",
    }
    assert expected <= set(selected)
    assert selected["context_strength_source"] == "config/business_rules.toml"
    assert selected["selection_metric"] == "NDCG@5"
    assert set(selected["validation"]["metrics"]) == {"P@5", "R@5", "MRR", "NDCG@5"}
    assert set(selected["test"]["metrics"]) == {"P@5", "R@5", "MRR", "NDCG@5"}
    assert (output / selected["weights_file"]).exists()
    assert (output / "metrics.json").exists()
    assert set(selected["data_sha256"]) == {
        "val_grid.csv",
        "test_grid.csv",
        "pairs.csv",
    }


def test_learned_weights_exclude_validation_profiles(selection_run):
    _, _, output = selection_run
    metrics = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    pairs = pd.read_csv(PROCESSED_DIR / "pairs.csv")
    val_ids = set(pd.read_csv(PROCESSED_DIR / "val_grid.csv")["profile_id"])
    train = pairs[pairs["split"] == "train"]
    excluded = int(train["profile_id"].isin(val_ids).sum())
    assert excluded > 0
    assert metrics["training"]["none"]["n_excluded_validation_pairs"] == excluded
    assert metrics["training"]["none"]["n_pairs"] == len(train) - excluded


# 8. Séparation des jeux et absence de fuite
def test_validation_and_test_are_disjoint():
    val = pd.read_csv(PROCESSED_DIR / "val_grid.csv")
    test = pd.read_csv(PROCESSED_DIR / "test_grid.csv")
    pairs = pd.read_csv(PROCESSED_DIR / "pairs.csv")
    assert not set(val["profile_id"]) & set(test["profile_id"])
    assert not set(val["offer_id"]) & set(test["offer_id"])
    train_profiles = set(pairs.loc[pairs["split"] == "train", "profile_id"])
    assert set(val["profile_id"]) <= train_profiles


def test_validation_grid_is_reproducible():
    profiles = pd.read_csv(PROCESSED_DIR / "profiles.csv")
    offers = pd.read_csv(PROCESSED_DIR / "offers.csv")
    pairs = pd.read_csv(PROCESSED_DIR / "pairs.csv")
    rebuilt = build_validation_grid.build_validation_grid(profiles, offers, pairs)
    saved = pd.read_csv(PROCESSED_DIR / "val_grid.csv")
    pd.testing.assert_frame_equal(rebuilt, saved)


class RecordingEngine:
    """Faux moteur : note chaque paire et retient les profils vus."""

    def __init__(self):
        self.seen = []

    def score(self, profile, offer):
        self.seen.append(profile["profile_id"])
        return MatchResult(
            offer_id=offer["offer_id"],
            score=0.0,
            parts={
                "skills": offer["skills"],
                "experience": 1.0 - offer["skills"],
                "location": 1.0,  # critère de contexte : ignoré par l'apprentissage
            },
        )


def test_learn_relevance_weights_ignores_excluded_profiles():
    profiles = {p: {"profile_id": p} for p in ("P1", "P2", "V1")}
    offers = {
        "O1": {"offer_id": "O1", "skills": 0.9},
        "O2": {"offer_id": "O2", "skills": 0.1},
    }
    pairs = pd.DataFrame(
        {
            "profile_id": ["P1", "P1", "P2", "P2", "V1", "V1"],
            "offer_id": ["O1", "O2", "O1", "O2", "O1", "O2"],
            "silver_label": [2, 0, 2, 0, 0, 2],
        }
    )
    engine = RecordingEngine()
    learned = learn_relevance_weights(
        engine, pairs, profiles, offers, excluded_profiles={"V1"}
    )
    assert "V1" not in engine.seen
    assert learned["n_pairs"] == 4
    assert learned["n_excluded"] == 2
    assert set(learned["weights"]) == {"skills", "experience"}  # pas de contexte


# 9. --no-mlflow n'importe pas MLflow
def test_no_mlflow_does_not_import_mlflow(tmp_path, monkeypatch):
    monkeypatch.delitem(sys.modules, "mlflow", raising=False)
    # Toute tentative « import mlflow » lèverait ImportError.
    monkeypatch.setitem(sys.modules, "mlflow", None)
    code = train_and_select.main(
        [
            "--no-mlflow",
            "--models",
            "none",
            "--config",
            str(write_config(tmp_path / "validation.toml", 0.5)),
            "--output-dir",
            str(tmp_path / "models"),
        ]
    )
    assert code == 0
    assert sys.modules["mlflow"] is None  # jamais remplacé par le vrai module
    assert (tmp_path / "models" / "selected_config.json").exists()


# Avertissement interne à MLflow 3.18 / SQLAlchemy (stratégie « noload »),
# hors de notre code : filtré pour ce seul test.
@pytest.mark.filterwarnings("ignore:.*noload.*:DeprecationWarning")
def test_mlflow_tracker_logs_to_a_temporary_store(tmp_path):
    """Seul test qui utilise le vrai MLflow : ignoré s'il n'est pas installé."""
    mlflow = pytest.importorskip("mlflow")
    uri = f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}"
    tracker = train_and_select.MlflowTracker(uri, "test", tmp_path / "artifacts")
    weights = tmp_path / "w.toml"
    weights.write_text("[weights]\nskills = 1.0\n", encoding="utf-8")
    run_id = tracker.log_run(
        "final_test",
        {"engine": "règles"},
        {"NDCG@5": 0.7},
        tags={"split": "test"},
        dicts={"weights.json": {"skills": 1.0}},
        files=[weights],
    )
    run = mlflow.MlflowClient(tracking_uri=uri).get_run(run_id)
    assert run.data.metrics == {"NDCG_at_5": 0.7}
    assert run.data.tags["split"] == "test"
    artifacts = {a.path for a in mlflow.MlflowClient(uri).list_artifacts(run_id)}
    assert artifacts == {"weights.json", "w.toml"}
