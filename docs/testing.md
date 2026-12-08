# Validation du projet

## Environnement testé

- Date : 7 décembre 2026
- Commit de base : `42e6c43`
- Branche testée : `feature/backend-api-v1` (modifications locales non commitées)
- Python : `3.12.10`
- Environnement : `.venv`

## Baseline de la phase 0

| Commande | Résultat |
| --- | --- |
| `pytest --collect-only -q` | 84 tests collectés |
| `pytest -q` | 84 tests réussis |
| `ruff check --no-cache .` | Tous les contrôles réussis |
| `black --check src tests scripts` | 37 fichiers conformes après correction du formatage de `scripts/check_samples.py` |
| `python scripts/check_dataset.py` | 300 profils, 150 offres et 1 742 paires ; aucun problème détecté |
| `python scripts/check_samples.py` | 48/48 champs corrects |

## Validation finale de l'API

| Commande | Résultat |
| --- | --- |
| `pytest --collect-only -q` | 96 tests collectés |
| `pytest -q` | 96 tests réussis en 4,99 s |
| `pytest -q tests/test_api.py` | 12 tests API réussis sans avertissement |
| `ruff check --no-cache .` | Tous les contrôles réussis |
| `black --check src tests scripts` | 43 fichiers conformes |
| `python scripts/check_dataset.py` | 300 profils, 150 offres et 1 742 paires ; aucun problème détecté |
| `python scripts/check_samples.py` | 48/48 champs corrects |
| `git diff --check` | Aucune erreur d'espace ou de fin de ligne |

Un smoke test HTTP avec le vrai `Recommender` en mode `none` a aussi retourné
`200` pour `/ready` et `/api/v1/matching/predict`. Il a produit trois
recommandations issues du dataset sans charger ni télécharger d'embeddings.

## Avertissements et limites

- Le fichier `cv_09_scanne.pdf` est refusé comme prévu : le projet ne prend pas en charge l'OCR des CV scannés.
- Les tests API injectent un faux moteur et ne téléchargent aucun modèle. Le
  smoke test séparé utilise le vrai moteur local sans embeddings.
- Ces résultats valident le code et les données présents localement ; ils ne constituent pas une mesure de performance en production.
- Le score de matching est un indice de correspondance explicable, pas une probabilité d'embauche ni une décision automatique.
