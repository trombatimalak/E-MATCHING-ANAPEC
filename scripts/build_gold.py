"""Construit le jeu de référence humain (gold) à partir de deux annotateurs."""

import csv
import sys
from pathlib import Path

from ematching.annotation import read_labels
from ematching.guideline import guideline_label

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "annotations"
PROCESSED = ROOT / "data" / "processed"
VALID = {"0", "1", "2"}


def read_table(path: Path, key: str) -> dict:
    with open(path, encoding="utf-8", newline="") as handle:
        return {row[key]: row for row in csv.DictReader(handle)}


def write_template(path, disagreements, first, second, sheet) -> None:
    profiles = read_table(PROCESSED / "profiles.csv", "profile_id")
    offers = read_table(PROCESSED / "offers.csv", "offer_id")
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["pair_id", "label_1", "label_2", "proposed_label", "final_label"]
        )
        for pair_id in disagreements:
            profile = profiles[sheet[pair_id]["profile_id"]]
            offer = offers[sheet[pair_id]["offer_id"]]
            proposed = guideline_label(profile, offer)
            writer.writerow([pair_id, first[pair_id], second[pair_id], proposed, ""])


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    accept = "--accept-proposed" in sys.argv
    if len(args) < 2:
        sys.exit(
            "Usage : python scripts/build_gold.py f1.csv f2.csv [--accept-proposed]"
        )
    first, second = read_labels(args[0]), read_labels(args[1])
    sheet = read_table(Path(args[0]), "pair_id")
    common = sorted(first.keys() & second.keys())
    disagreements = [p for p in common if first[p] != second[p]]

    adjudication = OUT_DIR / "adjudication.csv"
    if not adjudication.exists():
        write_template(adjudication, disagreements, first, second, sheet)
        sys.exit(
            f"{adjudication} créé avec {len(disagreements)} désaccords et une "
            "proposition issue de la règle. Revoyez-les à deux : écrivez final_label "
            "pour les cas que vous tranchez autrement, puis relancez la commande "
            "avec --accept-proposed pour garder la proposition ailleurs."
        )

    decided = {}
    with open(adjudication, encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            value = row["final_label"].strip()
            if not value and accept:
                value = row["proposed_label"].strip()
            decided[row["pair_id"]] = value
    missing = [p for p in disagreements if decided.get(p, "") not in VALID]
    if missing:
        sys.exit(
            f"final_label manquant pour {len(missing)} paires (ou utilisez --accept-proposed)."
        )

    with open(OUT_DIR / "gold_100.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["pair_id", "label", "source"])
        for pair_id in common:
            if first[pair_id] == second[pair_id]:
                writer.writerow([pair_id, first[pair_id], "accord"])
            else:
                writer.writerow([pair_id, decided[pair_id], "tranché"])
    print(
        f"gold_100.csv écrit : {len(common)} paires, dont {len(disagreements)} tranchées"
    )


if __name__ == "__main__":
    main()
