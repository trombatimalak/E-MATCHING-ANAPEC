"""Liste les désaccords entre deux annotateurs, avec des repères chiffrés."""

import csv
import sys
from pathlib import Path

from ematching.annotation import read_labels

DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
SEP = "|"
EDUCATION = {"Bac": 0, "Bac+2": 1, "Bac+3": 2, "Bac+5": 3}


def read_table(name: str, key: str) -> dict:
    with open(DATA / name, encoding="utf-8", newline="") as handle:
        return {row[key]: row for row in csv.DictReader(handle)}


def split_skills(value: str) -> list[str]:
    return [item.strip() for item in (value or "").split(SEP) if item.strip()]


def profile_title(profile: dict) -> str:
    return profile["cv_text"].split(". Formation")[0].replace("Profil ", "")


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit("Usage : python scripts/list_disagreements.py f1.csv f2.csv")
    first, second = read_labels(sys.argv[1]), read_labels(sys.argv[2])
    with open(sys.argv[1], encoding="utf-8", newline="") as handle:
        sheet = {row["pair_id"]: row for row in csv.DictReader(handle)}
    profiles = read_table("profiles.csv", "profile_id")
    offers = read_table("offers.csv", "offer_id")

    common = first.keys() & second.keys()
    differences = sorted(p for p in common if first[p] != second[p])
    print(f"{len(differences)} désaccords sur {len(common)} paires\n")

    for pair_id in differences:
        profile = profiles[sheet[pair_id]["profile_id"]]
        offer = offers[sheet[pair_id]["offer_id"]]
        required = split_skills(offer["required_skills"])
        have = set(split_skills(profile["skills"]))
        shared = [skill for skill in required if skill in have]
        years, minimum = (
            int(profile["years_experience"]),
            int(offer["min_experience_years"]),
        )
        edu_gap = max(
            0,
            EDUCATION[offer["education_level"]] - EDUCATION[profile["education_level"]],
        )
        same_domain = profile["desired_job"] == offer["target_job"]

        print(
            f"--- {pair_id} : annotateur 1 = {first[pair_id]}, "
            f"annotateur 2 = {second[pair_id]}"
        )
        print(f"Profil : {profile_title(profile)} | Offre : {offer['title']}")
        print(f"Même domaine : {'oui' if same_domain else 'non'}")
        print(f"Compétences requises couvertes : {len(shared)}/{len(required)}")
        if shared:
            print("   en commun : " + ", ".join(shared))
        print(
            f"Expérience : {years} an(s) pour {minimum} requis "
            f"(écart : {max(0, minimum - years)}) | études : "
            f"{profile['education_level']} pour {offer['education_level']} "
            f"(écart : {edu_gap} niveau)\n"
        )


if __name__ == "__main__":
    main()
