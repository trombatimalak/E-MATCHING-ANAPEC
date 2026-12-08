"""Compare le parsing des CV d'exemple au corrigé expected.csv."""

import csv
from pathlib import Path

from ematching.cv_parser import parse_cv

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples" / "cv"
FIELDS = ["education_level", "years_experience", "city", "languages"]


def main() -> None:
    with open(SAMPLES / "expected.csv", encoding="utf-8-sig", newline="") as handle:
        expected = list(csv.DictReader(handle))

    checked = wrong = 0
    for row in expected:
        try:
            cv = parse_cv(SAMPLES / row["cv_file"])
        except Exception as error:
            print(f"{row['cv_file']:46s} REFUSÉ : {error}")
            continue
        for field in FIELDS:
            checked += 1
            found = str(getattr(cv, field))
            if found != row[field]:
                wrong += 1
                print(
                    f"{row['cv_file']:46s} {field}: trouvé {found!r}, attendu {row[field]!r}"
                )
    print(f"\n{checked - wrong}/{checked} champs corrects")


if __name__ == "__main__":
    main()
