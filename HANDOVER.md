# Handover E-Matching ANAPEC

Ce document transmet l'état technique vérifié du projet. Il doit rester factuel :
aucune métrique ou validation ne doit y être ajoutée sans avoir été exécutée.

## Règle de maintenance obligatoire

Toute modification future du projet doit mettre à jour `HANDOVER.md` dans le même
changement. La mise à jour doit indiquer au minimum :

- ce qui a été ajouté, modifié ou supprimé ;
- la branche ou la phase concernée ;
- les validations réellement exécutées et leurs résultats ;
- les limites, composants temporaires et décisions encore ouvertes ;
- la prochaine tâche recommandée.

## Dépôt et principes permanents

- Dépôt : `https://github.com/trombatimalak/E-MATCHING-ANAPEC.git`
- Branche principale : `main`
- Commit de base commun aux travaux actuels : `42e6c43`
- Le vrai moteur est `Recommender` dans `src/ematching/prediction.py`.
- Le domaine de matching doit rester indépendant de FastAPI et PostgreSQL.
- Le score est un indice de correspondance, pas une probabilité d'embauche.
- Les données sensibles ne doivent pas participer au classement.
- Les tests API ne doivent télécharger ni Qwen ni PyTorch.
- API, base de données, MLflow, Docker applicatif et Kubernetes restent des
  phases distinctes.

## Phase 0 — Stabilisation de la qualité

Travail réalisé :

- correction Black de `scripts/check_samples.py` uniquement ;
- création de `docs/testing.md` ;
- création des consignes permanentes `AGENTS.md` sur la branche API.

Baseline vérifiée le 7 décembre 2026 :

- Python 3.12.10 ;
- 84 tests collectés et 84 réussis ;
- Ruff réussi ;
- Black : 37 fichiers conformes après correction ;
- dataset : 300 profils, 150 offres et 1 742 paires, aucun problème ;
- parsing : 48/48 champs corrects ;
- le CV scanné est refusé comme prévu, car aucun OCR n'est implémenté.

## Phases 1 et 2 — API FastAPI v1

Branche locale : `feature/backend-api-v1`

Commit local :

```text
2a8840a Add FastAPI matching API v1
```

Travail réalisé :

- structure `src/ematching/api/` ;
- `GET /health` ;
- `GET /ready` avec réponse 503 si le moteur est indisponible ;
- `GET /api/v1/models/info` ;
- `POST /api/v1/matching/predict` utilisant le vrai
  `Recommender.recommend_profile(...)` ;
- schémas Pydantic stricts et refus des champs inconnus ;
- validation de `limit` entre 1 et 50 et de l'expérience positive ou nulle ;
- conversion des listes de compétences et langues au format `|` du moteur ;
- chargement unique du moteur dans le lifespan FastAPI ;
- configuration par `EMATCHING_MODEL`, avec `none` comme mode local léger ;
- injection d'un faux `Recommender` dans les tests ;
- erreurs HTTP compréhensibles pour validation, indisponibilité et calcul ;
- contrat documenté dans `docs/api_contract.md`.

Validations exécutées :

- 96 tests collectés et 96 réussis ;
- 12 tests API réussis sans avertissement ;
- Ruff réussi ;
- Black : 43 fichiers conformes ;
- smoke test avec le vrai `Recommender` en mode `none` : `/ready` et `/predict`
  ont retourné 200 sans télécharger d'embeddings.

## Phase 3 — PostgreSQL et pgvector

Branche de travail : `feature/db-schema-validation`

Schéma source examiné sans fusion automatique :

```text
99ec9a2 Add PostgreSQL/pgvector schema
```

Problème reproduit : le schéma d'origine s'appliquait une fois, puis sa seconde
exécution quittait avec le code 3 sur `relation "users" already exists`.

Travail réalisé :

- reprise de `db/schema.sql` et `docs/database.md` depuis le commit examiné ;
- schéma rendu transactionnel et réexécutable avec `BEGIN`/`COMMIT` et les
  clauses `IF NOT EXISTS` ;
- ajout de `compose.db.yaml` pour PostgreSQL 16 avec pgvector ;
- ajout de `db/check_schema.sql` ;
- ajout de `scripts/check_database.sh` ;
- ajout du rapport `docs/database_testing.md` ;
- ajout de `HANDOVER.md` et de sa règle de maintenance obligatoire ;
- port local configurable avec `EMATCHING_DB_PORT`, par défaut 5433 ;
- volumes Docker conservés après les tests, conteneurs arrêtés.

Validations exécutées le 8 décembre 2026 :

- PostgreSQL 16.16 ;
- pgvector 1.0.0 ;
- 12 tables attendues ;
- 12 relations de clé étrangère contrôlées ;
- contraintes de rôle, expérience, contrat et score contrôlées ;
- 2 index HNSW avec `vector_cosine_ops` ;
- insertion de vecteurs 1024 réussie ;
- vecteur de dimension 3 correctement rejeté ;
- seconde application du schéma réussie ;
- persistance confirmée après redémarrage ;
- même validation réussie sur un volume Docker neuf isolé ;
- 84 tests Python collectés et réussis ;
- Ruff, Black, contrôle du dataset et parsing réussis.

Données simulées : les lignes `DB-*` et le mot de passe Compose sont réservés
au contrôle local. Ils ne constituent pas des données de production.

## Décision embeddings

Choix officiel : **Qwen3-0.6B avec des vecteurs de 1024 dimensions**.

- Les colonnes PostgreSQL restent `vector(1024)`.
- e5-small 384 reste une solution de secours pour une machine limitée.
- e5-small ne doit pas partager les colonnes 1024 ; son adoption demanderait une
  migration ou des tables d'embeddings séparées.
- Le mode `model=none` reste utilisé pour les tests API légers.

## Prochaine tranche — Persistance backend v1

Prérequis : faire relire et intégrer les travaux API et DB dans `main`, puis créer
`feature/backend-persistence-v1` depuis un `main` actualisé.

Périmètre recommandé :

1. définir des interfaces de repository pour profils, offres et résultats ;
2. garder `Recommender` sans dépendance FastAPI ou PostgreSQL ;
3. injecter les repositories et la connexion dans la couche API ;
4. persister et relire profils, offres et `MatchResult` sans modifier le calcul ;
5. ajouter des tests d'intégration PostgreSQL isolés ;
6. documenter le contrat, les transactions et les erreurs ;
7. exécuter pytest, Ruff, Black, les contrôles de données et le contrôle DB ;
8. mettre à jour ce `HANDOVER.md` dans le même changement.

Hors périmètre de cette tranche : MLflow, Kubernetes, stockage de fichiers CV,
OCR et chargement automatique de Qwen dans les tests.

Après la persistance, ajouter progressivement les endpoints utilisant
`recommend_text(...)`, puis `recommend(...)` pour les CV PDF/DOCX.

## État de livraison GitHub

Branches publiées le 8 décembre 2026 :

- `feature/backend-api-v1` au commit `2a8840a` ;
- `feature/db-schema-validation` à partir du commit `9155ab6`.

La création automatisée des PR a été tentée après autorisation explicite,
mais la connexion GitHub a répondu `403 Resource not accessible by integration`.
Aucune PR ouverte n'a été trouvée ensuite pour ces branches. Les PR doivent donc
être créées manuellement depuis les liens de comparaison GitHub. Aucune fusion
n'a été effectuée.
