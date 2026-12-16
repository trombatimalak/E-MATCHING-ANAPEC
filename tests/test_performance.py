"""Tests du contrôle automatique des performances JMeter."""

import csv
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "performance" / "check_results.py"


def run_check(tmp_path, rows):
    """Créer un JTL synthétique et exécuter le vérificateur."""
    jtl = tmp_path / "results.jtl"

    with jtl.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["elapsed", "success", "responseCode"])
        writer.writeheader()
        writer.writerows(rows)

    # Utiliser le Python de l'environnement virtuel courant
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(jtl)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_performance_pass(tmp_path):
    """Accepter un rapport respectant les deux seuils."""
    rows = [
        {"elapsed": 10, "success": "true", "responseCode": "200"},
        {"elapsed": 20, "success": "true", "responseCode": "200"},
        {"elapsed": 30, "success": "true", "responseCode": "200"},
    ]

    result = run_check(tmp_path, rows)

    assert result.returncode == 0
    assert "VALIDATION : PASS" in result.stdout


def test_performance_fails_on_p95(tmp_path):
    """Bloquer si le P95 dépasse 500 ms."""
    rows = [
        {"elapsed": 600, "success": "true", "responseCode": "200"},
        {"elapsed": 700, "success": "true", "responseCode": "200"},
        {"elapsed": 800, "success": "true", "responseCode": "200"},
    ]

    result = run_check(tmp_path, rows)

    assert result.returncode == 1
    assert "P95 : 800.00 ms" in result.stdout
    assert "VALIDATION : FAIL" in result.stdout


def test_performance_fails_on_error_rate(tmp_path):
    """Bloquer si le taux d'erreur dépasse 1 %."""
    rows = [
        {"elapsed": 10, "success": "true", "responseCode": "200"},
        {"elapsed": 12, "success": "false", "responseCode": "500"},
        {"elapsed": 11, "success": "true", "responseCode": "200"},
    ]

    result = run_check(tmp_path, rows)

    assert result.returncode == 1
    assert "33.33 %" in result.stdout
    assert "VALIDATION : FAIL" in result.stdout


@pytest.mark.parametrize(
    "content",
    [
        "",
        "elapsed,success,responseCode\n",
        "elapsed,success\n10,true\n",
        "elapsed,success,responseCode\ninvalid,true,200\n",
    ],
)
def test_performance_rejects_invalid_jtl(tmp_path, content):
    """Rejeter les rapports vides, incomplets ou invalides."""
    jtl = tmp_path / "invalid.jtl"
    jtl.write_text(content, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(jtl)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 2
    assert "ERREUR" in result.stderr
