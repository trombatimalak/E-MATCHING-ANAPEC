"""Validation des performances JMeter pour E-Matching ANAPEC."""

import argparse
import csv
import math
import sys
from pathlib import Path

MAX_ERROR_RATE = 1.0  # Pourcentage maximal autorisé
MAX_P95_MS = 500.0  # Temps P95 maximal autorisé (ms)


def check_performance(jtl_path: Path) -> bool:
    """Analyse le rapport JTL et vérifie les seuils de performance."""

    with jtl_path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        required = {"elapsed", "success", "responseCode"}

        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Colonnes JTL obligatoires manquantes")

        rows = list(reader)

    if not rows:
        raise ValueError("Le rapport JTL est vide")

    durations = []
    errors = 0

    for row in rows:
        # Temps de réponse JMeter, exprimé en millisecondes
        duration = float(row["elapsed"])
        if not math.isfinite(duration) or duration < 0:
            raise ValueError("Durée JMeter invalide")

        durations.append(duration)

        # Une erreur JMeter ou un code HTTP non-2xx compte comme échec
        success = row["success"].strip().lower() == "true"
        code = row["responseCode"].strip()

        if not success or not code.startswith("2"):
            errors += 1

    # Calcul du percentile 95 (méthode du rang supérieur)
    durations.sort()
    index_p95 = math.ceil(0.95 * len(durations)) - 1
    p95 = durations[index_p95]

    total = len(rows)
    error_rate = 100 * errors / total

    print("\n=== E-MATCHING ANAPEC — RAPPORT PERFORMANCE ===")
    print(f"Requêtes exécutées : {total}")
    print(f"Erreurs : {errors}")
    print(f"Taux d'erreur : {error_rate:.2f} % (seuil : {MAX_ERROR_RATE:.2f} %)")
    print(f"Temps moyen : {sum(durations) / total:.2f} ms")
    print(f"P95 : {p95:.2f} ms (seuil : {MAX_P95_MS:.0f} ms)")

    passed = error_rate <= MAX_ERROR_RATE and p95 <= MAX_P95_MS
    print(f"VALIDATION : {'PASS' if passed else 'FAIL'}")
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description="Vérification des résultats JMeter")
    parser.add_argument(
        "jtl",
        type=Path,
        help="Chemin vers le fichier results.jtl",
    )
    args = parser.parse_args()

    try:
        return 0 if check_performance(args.jtl) else 1
    except (OSError, ValueError) as exc:
        print(f"ERREUR : {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
