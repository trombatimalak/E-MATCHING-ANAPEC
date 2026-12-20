"""Construit le jeu de VALIDATION, tiré du split train (pairs.csv inchangé).

pairs.csv ne contient que train et test. Pour choisir une configuration sans
regarder le test, on réserve environ 20 % des profils d'entraînement :
- tirage stratifié par métier visé (même fonction assign_split que build_pairs),
  avec une graine fixe ;
- chaque profil de validation est croisé avec TOUTES les offres du split train ;
- labels provisoires calculés par la même fonction silver_label que build_pairs.

Résultat : data/processed/val_grid.csv (profile_id, offer_id, silver_label).
Les paires de pairs.csv dont le profil est dans val_grid.csv doivent être
EXCLUES de l'apprentissage des poids (voir ematching.model_selection), sinon la
validation serait biaisée (fuite).

Usage :
  python scripts/build_validation_grid.py
"""

import random

import pandas as pd

from build_pairs import SEED, assign_split, silver_label
from ematching.data import PROCESSED_DIR

VALIDATION_SHARE = 0.2
VAL_GRID = PROCESSED_DIR / "val_grid.csv"


def validation_profile_ids(
    profiles: pd.DataFrame,
    pairs: pd.DataFrame,
    share: float = VALIDATION_SHARE,
    seed: int = SEED,
) -> set[str]:
    """Profils d'entraînement réservés à la validation (stratifiés par métier)."""
    train_ids = set(pairs.loc[pairs["split"] == "train", "profile_id"])
    train_profiles = profiles[profiles["profile_id"].isin(train_ids)]
    split = assign_split(
        train_profiles,
        "profile_id",
        "desired_job",
        random.Random(seed),
        share=share,
        held_out="validation",
    )
    return {identifier for identifier, name in split.items() if name == "validation"}


def build_validation_grid(
    profiles: pd.DataFrame,
    offers: pd.DataFrame,
    pairs: pd.DataFrame,
    share: float = VALIDATION_SHARE,
    seed: int = SEED,
) -> pd.DataFrame:
    """Grille profils de validation x offres train, avec label provisoire."""
    val_ids = validation_profile_ids(profiles, pairs, share, seed)
    train_offer_ids = set(pairs.loc[pairs["split"] == "train", "offer_id"])
    val_profiles = profiles[profiles["profile_id"].isin(val_ids)]
    train_offers = offers[offers["offer_id"].isin(train_offer_ids)]
    rows = [
        {
            "profile_id": profile["profile_id"],
            "offer_id": offer["offer_id"],
            "silver_label": silver_label(profile, offer),
        }
        for profile in val_profiles.to_dict("records")
        for offer in train_offers.to_dict("records")
    ]
    grid = pd.DataFrame(rows, columns=["profile_id", "offer_id", "silver_label"])
    return grid.sort_values(["profile_id", "offer_id"]).reset_index(drop=True)


def main() -> None:
    profiles = pd.read_csv(PROCESSED_DIR / "profiles.csv")
    offers = pd.read_csv(PROCESSED_DIR / "offers.csv")
    pairs = pd.read_csv(PROCESSED_DIR / "pairs.csv")

    grid = build_validation_grid(profiles, offers, pairs)
    grid.to_csv(VAL_GRID, index=False)

    n_profiles, n_offers = grid["profile_id"].nunique(), grid["offer_id"].nunique()
    n_train = pairs.loc[pairs["split"] == "train", "profile_id"].nunique()
    print(
        f"Validation : {n_profiles} profils (sur {n_train} profils train) x "
        f"{n_offers} offres train = {len(grid)} paires"
    )
    counts = grid["silver_label"].value_counts().sort_index()
    for label, count in counts.items():
        print(f"  label {label} : {count:5d} ({count / len(grid):.1%})")
    with_relevant = grid[grid["silver_label"] == 2]["profile_id"].nunique()
    print(f"  profils avec au moins une offre pertinente : {with_relevant}")
    print(f"Écrit : {VAL_GRID}")


if __name__ == "__main__":
    main()
