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

## Validation finale de la persistance

Environnement : 8 décembre 2026, branche
`feature/backend-persistence-v1`, Python 3.12.10.

| Commande | Résultat |
| --- | --- |
| `pytest --collect-only -q` avec `EMATCHING_TEST_DATABASE_URL` | 101 tests collectés |
| `pytest -q` avec `EMATCHING_TEST_DATABASE_URL` | 101 tests réussis en 5,94 s |
| `pytest -q` sans URL DB | 99 tests réussis et 2 tests PostgreSQL ignorés en 7,39 s |
| `pytest -q tests/test_api.py` | 15 tests API réussis |
| `pytest -q tests/test_persistence_postgres.py` | 2 tests PostgreSQL réussis |
| `ruff check --no-cache .` | Tous les contrôles réussis |
| `black --check src tests scripts` | 47 fichiers conformes |
| `python scripts/check_dataset.py` | 300 profils, 150 offres et 1 742 paires ; aucun problème détecté |
| `python scripts/check_samples.py` | 48/48 champs corrects |
| `sh scripts/check_database.sh` | Schéma, migration, contraintes, HNSW, vecteurs 1024 et persistance validés |
| validation sur un volume neuf isolé | Contrôle DB et test repository réussis |
| `git diff --check` | Aucune erreur d'espace ou de fin de ligne |

## Validation finale de la recommandation texte

Environnement : 8 décembre 2026, branche `feature/api-recommend-text-v1`,
Python 3.12.10.

| Commande | Résultat |
| --- | --- |
| `pytest --collect-only -q` avec `EMATCHING_TEST_DATABASE_URL` | 104 tests collectés |
| `pytest -q` avec `EMATCHING_TEST_DATABASE_URL` | 104 tests réussis en 7,50 s |
| `pytest -q tests/test_api.py` | 18 tests API réussis |
| `pytest -q` sans URL DB | 102 tests réussis et 2 tests PostgreSQL ignorés en 7,37 s |
| `ruff check --no-cache .` | Tous les contrôles réussis |
| `black --check src tests scripts` | 47 fichiers conformes |
| `python scripts/check_dataset.py` | 300 profils, 150 offres et 1 742 paires ; aucun problème détecté |
| `python scripts/check_samples.py` | 48/48 champs corrects |
| `git diff --check` | Aucune erreur d'espace ou de fin de ligne |

## Avertissements et limites

- Le fichier `cv_09_scanne.pdf` est refusé comme prévu : le projet ne prend pas en charge l'OCR des CV scannés.
- Les tests API injectent un faux moteur et ne téléchargent aucun modèle. Le
  smoke test séparé utilise le vrai moteur local sans embeddings.
- Ces résultats valident le code et les données présents localement ; ils ne constituent pas une mesure de performance en production.
- Le score de matching est un indice de correspondance explicable, pas une probabilité d'embauche ni une décision automatique.

## Validation finale de l'upload de CV

Environnement : 9 décembre 2026, branche `feature/api-cv-upload-v1`, Python
3.12.10.

| Commande | Résultat |
| --- | --- |
| `pytest --collect-only -q` | 110 tests collectés |
| `pytest -q` sans URL DB | 108 tests réussis et 2 tests PostgreSQL ignorés en 6,65 s |
| `pytest -q tests/test_api.py` | 24 tests API réussis avec faux moteur |
| `ruff check --no-cache .` | Tous les contrôles réussis |
| `black --check src tests scripts` | 48 fichiers conformes |
| `python scripts/check_dataset.py` | 300 profils, 150 offres et 1 742 paires ; aucun problème détecté |
| `python scripts/check_samples.py` | 48/48 champs corrects |
| `git diff --check` | Aucune erreur d'espace ou de fin de ligne |

Les tests couvrent les uploads PDF et DOCX, le type MIME, la signature, la
limite de 5 Mio, les paramètres de formulaire, la persistance et la suppression
du fichier temporaire après succès ou erreur. Les deux tests d'intégration
PostgreSQL n'ont pas été rejoués, car le daemon Docker local n'était pas
démarré ; leur skip est explicite et ne masque pas un échec.
