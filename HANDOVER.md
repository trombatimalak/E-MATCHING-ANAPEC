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

## Phase 4 — Persistance backend v1

Branche : `feature/backend-persistence-v1`, créée depuis `main` au commit de
fusion DB `ed0830b` après les PR #4 et #5.

Travail ajouté :

- contrat `PredictionRepository`, indépendant de FastAPI et PostgreSQL ;
- implémentation atomique `PostgresPredictionRepository` avec psycopg ;
- configuration optionnelle par `EMATCHING_DATABASE_URL` ;
- injection et cycle de vie du repository dans FastAPI ;
- réponse 503 lorsque la persistance configurée est indisponible ;
- upsert et relecture des profils et offres ;
- refus des profils sans identifiant et des offres sans identifiant ou titre,
  sans fabriquer de valeur de remplacement ;
- remplacement et relecture des `MatchResult` par profil et moteur ;
- migration `001_persistence_payload.sql` réexécutable ;
- conservation des listes brutes de compétences sans fabriquer d'URI ESCO ;
- tests API avec repository simulé ;
- tests d'intégration PostgreSQL isolés, dont un parcours vertical API vers DB
  avec faux `Recommender` ;
- documentation `docs/persistence.md` ;
- ajout dans `AGENTS.md` de la mise à jour obligatoire du handover.

Validation finale exécutée le 8 décembre 2026 :

- migration appliquée deux fois sans erreur ;
- contrôle DB complet réussi ;
- validation répétée sur un volume PostgreSQL neuf isolé ;
- 101 tests collectés et 101 réussis avec l'intégration PostgreSQL active ;
- mode CI sans URL DB : 99 tests réussis et 2 intégrations explicitement ignorées ;
- 15 tests API réussis avec repositories simulés ;
- 2 tests PostgreSQL réussis : round-trip repository et parcours API vers DB ;
- test de round-trip PostgreSQL réussi sur les deux volumes ;
- expérience décimale 2,5 conservée ;
- remplacement atomique des résultats vérifié ;
- Ruff réussi ;
- Black : 47 fichiers conformes ;
- dataset : 300 profils, 150 offres et 1 742 paires, aucun problème ;
- parsing : 48/48 champs corrects, avec refus attendu du CV scanné.

Limites : connexion unique par processus, aucun pool, aucun endpoint de lecture de
l'historique et aucune persistance de fichier CV. MLflow, Kubernetes et OCR
restent hors périmètre.

Livraison : le commit fonctionnel `1befbd2` (`Add PostgreSQL prediction
persistence`) a été poussé sur `origin/feature/backend-persistence-v1` le
8 décembre 2026. La PR #6 a ensuite été créée manuellement et fusionnée dans
`main` au commit `fe28257`.

## Phase 5 — Recommandation depuis un texte de CV

Branche : `feature/api-recommend-text-v1`, créée depuis `main` au commit de
fusion de la persistance `fe28257`.

Travail ajouté :

- `POST /api/v1/matching/predict-text` ;
- appel au vrai `Recommender.recommend_text(...)`, sans second moteur ;
- `profile_id` obligatoire et réattribué avant la persistance ;
- texte nettoyé, non vide et limité à 50 000 caractères ;
- refus des champs inconnus et conservation de `limit` entre 1 et 50 ;
- réutilisation de la même transformation de réponse et de la même
  persistance que `/predict` ;
- message 500 stable en cas d'échec d'analyse ;
- tests API avec faux `Recommender` et faux repository, sans Qwen ni PyTorch ;
- contrat ajouté à `docs/api_contract.md`.

Validation finale exécutée le 8 décembre 2026 :

- 104 tests collectés et 104 réussis avec PostgreSQL actif ;
- 18 tests API réussis avec faux moteur et faux repository ;
- mode sans DB : 102 tests réussis et 2 intégrations ignorées ;
- Ruff réussi ;
- Black : 47 fichiers conformes ;
- dataset : 300 profils, 150 offres et 1 742 paires, aucun problème ;
- parsing : 48/48 champs corrects, avec refus attendu du CV scanné ;
- `git diff --check` réussi.

Livraison : le commit fonctionnel `3a9cab6` (`Add CV text recommendation
endpoint`) a été poussé sur `origin/feature/api-recommend-text-v1` le
8 décembre 2026. La PR #7 a été créée manuellement puis fusionnée dans
`main` au commit `7064881`.

## Phase 6 — Upload et recommandation depuis un fichier CV

Branche : `feature/api-cv-upload-v1`, créée depuis `main` au commit de fusion de
la recommandation texte `7064881`.

Travail ajouté :

- `POST /api/v1/matching/predict-file` en `multipart/form-data` ;
- appel au vrai `Recommender.recommend(...)`, sans second moteur ;
- prise en charge exclusive des PDF et DOCX avec contrôle de l'extension, du
  type MIME et de la signature du contenu ;
- taille maximale de 5 Mio, lue par blocs de 64 Kio ;
- `profile_id` obligatoire et réattribué avant la persistance ;
- conservation de `limit` entre 1 et 50 ;
- fichier temporaire suffixé correctement et supprimé dans tous les cas ;
- refus explicite en `422` des CV scannés sans texte, sans ajout d'OCR ;
- réponses distinctes pour format non pris en charge (`415`), contenu invalide
  (`422`), dépassement de taille (`413`) et erreur du moteur (`500`) ;
- aucune persistance du fichier CV ; le profil extrait et la recommandation
  réutilisent la persistance existante ;
- ajout de la dépendance minimale `python-multipart` ;
- tests API avec faux `Recommender` et faux repository, sans Qwen ni PyTorch ;
- contrat ajouté à `docs/api_contract.md`.

Validation finale exécutée le 9 décembre 2026 :

- 110 tests collectés ;
- mode sans DB : 108 tests réussis et 2 intégrations PostgreSQL explicitement
  ignorées ;
- 24 tests API réussis avec faux moteur et faux repository ;
- tests PostgreSQL non rejoués : le daemon Docker local n'était pas démarré ;
- Ruff réussi ;
- Black : 48 fichiers conformes ;
- dataset : 300 profils, 150 offres et 1 742 paires, aucun problème ;
- parsing : 48/48 champs corrects, avec refus attendu du CV scanné ;
- `git diff --check` réussi.

Livraison : le commit fonctionnel `1cbeb13` (`Add CV file upload recommendation
endpoint`) a été poussé sur `origin/feature/api-cv-upload-v1` le 9 décembre
2026. Les changements et leurs résultats ont été présentés avant l'autorisation
de push. La PR vers `main` reste à créer, sans fusion automatique.

Prochaine tranche recommandée après fusion : instrumentation MLflow dans une
branche distincte, sans mélanger ce travail avec Docker ou Kubernetes.

## État de livraison GitHub

Branches publiées le 8 décembre 2026 :

- `feature/backend-api-v1` au commit `2a8840a` ;
- `feature/db-schema-validation` à partir du commit `9155ab6`.

Les PR ont ensuite été créées manuellement et fusionnées dans cet ordre :

- PR #4 `feature/backend-api-v1`, commit de fusion `9cd78f6` ;
- PR #5 `feature/db-schema-validation`, commit de fusion `ed0830b`.
