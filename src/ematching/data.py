"""Chargement des données (ESCO, profils, offres)."""

import sys
from pathlib import Path

import pandas as pd


def _runtime_root() -> Path:
    """Racine des ressources, depuis les sources ou un wheel installé."""
    source_root = Path(__file__).resolve().parents[2]
    if (source_root / "data" / "processed").is_dir():
        return source_root
    return Path(sys.prefix)


PROJECT_ROOT = _runtime_root()
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
ESCO_DIR = RAW_DIR / "esco"


def load_csv(path: Path, **kwargs) -> pd.DataFrame:
    """Charge un fichier CSV."""
    return pd.read_csv(path, **kwargs)


def load_esco(name: str, lang: str = "fr", **kwargs) -> pd.DataFrame:
    """Charge une table ESCO, par exemple 'skills' ou 'occupations'."""
    return load_csv(ESCO_DIR / f"{name}_{lang}.csv", **kwargs)
