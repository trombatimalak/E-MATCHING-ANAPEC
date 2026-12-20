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

## P2 — Retours de l'équipe : contexte métier et évaluation humaine

Branche : `feature/p2-gold-eval`, à jour avec `main` (`ed0830b`).

Demandes traitées (messages de Malak et d'Imane) :

- le moteur ignorait le niveau du poste, la ville et le contrat ;
- évaluer le moteur sur les annotations humaines `gold_100.csv` ;
- seulement 8 paires sur 100 notées 2 : le réapprentissage des poids n'est pas fiable ;
- choix Qwen3 (1024) ou e5-small (384) : déjà tranché, voir « Décision embeddings ».

Travail réalisé :

- score en deux étapes :
  `score = pertinence × (1 − α + α × contexte)`. La pertinence (compétences,
  similarité sémantique, expérience, compétences souhaitées) dit si c'est le bon
  métier. Le contexte (ville : même ville 1, même région 0,5 ; niveau du poste
  selon l'intitulé et les années d'expérience ; diplôme ; contrat si le profil
  indique `contract_preference`) ne fait que moduler ce score : une offre d'un
  autre métier ne passe pas devant parce qu'elle est dans la bonne ville ;
- α = 0,3 et les poids du contexte sont dans `config/business_rules.toml` ;
- `MatchResult` : champs optionnels `relevance` et `context` (valeur par défaut
  `None`, compatibles avec l'API et la persistance) ;
- `Recommendation.to_dict()` : résultat en types JSON (les NaN deviennent `null`) ;
- `recommend_profile` accepte la clé optionnelle `contract_preference` (« CDI|CDD ») ;
- le `Recommender` utilise par défaut les pondérations a priori
  (`config/matching.toml`). Les pondérations apprises ne sont utilisées que si
  `weights_path` les désigne : sur `gold_100`, elles font moins bien ;
- `scripts/evaluate_gold.py` : Spearman et AUC sur `gold_100`, avec intervalle
  de confiance à 95 % (bootstrap) ;
- option `--context-strength` dans `evaluate_gold.py` et `evaluate_matching.py` ;
- `scripts/tune_weights.py` n'apprend plus que les critères de pertinence ;
  `config/matching_learned_qwen3-0.6b.toml` a été régénéré ;
- `scripts/demo_cv.py` affiche la pertinence et le contexte de chaque offre.

Validations exécutées le 8 décembre 2026 (poste Windows, Python 3.14, Qwen3-0.6B) :

- pytest : 103 tests réussis, Ruff et Black réussis ;
- `gold_100` (100 paires humaines, notes 0/1/2 : 44/48/8) :

| Configuration | Spearman [IC 95 %] | AUC≥1 [IC 95 %] |
|---|---|---|
| Recouvrement des compétences | 0,464 [0,28 ; 0,60] | 0,692 [0,61 ; 0,77] |
| Règles sans contexte | 0,397 [0,20 ; 0,56] | 0,665 [0,56 ; 0,76] |
| Qwen3, poids a priori | 0,512 [0,33 ; 0,66] | 0,755 [0,65 ; 0,85] |
| Qwen3, poids a priori + contexte | 0,460 [0,27 ; 0,61] | 0,722 [0,62 ; 0,82] |
| Qwen3, poids appris | 0,408 [0,21 ; 0,58] | 0,685 [0,58 ; 0,78] |

- jeu de test synthétique (90 profils × 48 offres), Qwen3 a priori :
  P@5 0,233 (maximum possible 0,271), R@5 0,896, MRR 0,616, NDCG@5 0,690 ;
- cas signalé par Malak (`cv_03_comptable.pdf`, 5 ans, Fès) avec Qwen3 :
  n°1 « expert-comptable — Fès, CDD », « assistant comptable — Agadir, Intérim »
  passe n°2 ;
- extraction des compétences (CV de contrôle) : précision 84 %, rappel 55 %
  (inchangé).

Limites et décisions ouvertes :

- α = 0,3 est une décision métier : `gold_100` ne peut pas la trancher, car le
  guide d'annotation traite la ville et le diplôme comme « souhaitables ». Le
  contexte baisse un peu l'accord avec `gold_100` (0,512 → 0,460) ;
- les intervalles de confiance se chevauchent : avec 100 paires, les écarts entre
  configurations restent incertains ;
- lexique : un essai de 67 expressions ajoutées sans regarder les CV de contrôle
  n'a pas amélioré le rappel (55 %) et a baissé la précision (84 % → 76 %). Il
  n'a pas été intégré ; il faut des CV écrits par une autre personne pour le
  mesurer honnêtement ;
- `config/matching_learned_e5-small.toml` n'a pas été régénéré (il n'est plus
  utilisé par défaut) ;
- API : la version `rule-semantic-v1` ne reflète pas le nouveau calcul ; la
  pertinence, le contexte et `contract_preference` ne sont pas encore exposés.

Prochaine tâche recommandée : obtenir 2 ou 3 CV fictifs écrits par une autre
personne, puis mesurer et enrichir le lexique sur ces CV.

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

## Phase 7 — Frontend Streamlit v1

Branche : `feature/frontend-streamlit-v1`, créée depuis
`feature/api-cv-upload-v1` au commit `dd972ec`, car l'upload n'était pas encore
fusionné dans `main`. Avant une PR frontend vers `main`, fusionner d'abord la PR
d'upload ou rebaser cette branche sur le nouveau `main`.

Travail ajouté :

- interface Streamlit cliente de FastAPI, sans second moteur de matching ;
- trois parcours : profil structuré, texte de CV et fichier PDF/DOCX ;
- URL FastAPI configurable dans l'interface ou par `EMATCHING_API_URL` ;
- contrôle manuel de disponibilité via `/ready` ;
- client HTTP isolé, injecté et testable avec gestion des erreurs réseau/API ;
- cache du client HTTP par URL pour réutiliser ses connexions ;
- affichage du classement, de l'indice de correspondance sur 100, des villes,
  contrats, compétences communes, compétences manquantes et avertissements ;
- mention explicite que l'indice n'est pas une probabilité d'embauche ;
- aucun chargement direct de Qwen, aucune connexion directe à PostgreSQL et
  aucune conservation de fichier par le frontend ;
- extra d'installation `frontend` avec Streamlit et HTTPX ;
- documentation dans `README.md` et `docs/frontend.md` ;
- tests HTTP avec `MockTransport` et test de rendu avec `AppTest`.

Validation finale exécutée le 9 décembre 2026 :

- 118 tests collectés ;
- 116 tests réussis et 2 intégrations PostgreSQL explicitement ignorées ;
- 8 tests frontend réussis ;
- Ruff réussi ;
- Black : 53 fichiers conformes ;
- dataset : 300 profils, 150 offres et 1 742 paires, aucun problème ;
- parsing : 48/48 champs corrects, avec refus attendu du CV scanné ;
- `git diff --check` réussi ;
- serveur Streamlit démarré sur le port 8501, santé `ok`, puis arrêté ;
- smoke test Streamlit vers FastAPI en mode léger : HTTP 200, aucune exception UI
  et cinq recommandations réelles du dataset pour un profil fictif.

Composants simulés : les tests unitaires du client utilisent
`httpx.MockTransport`. Le smoke test utilise le vrai `Recommender` en mode
`none`, sans Qwen ni PyTorch, et ne constitue pas une métrique de performance.

Limites : authentification, comptes utilisateurs, historique des recherches,
internationalisation et déploiement du frontend restent hors périmètre.

Livraison : le commit fonctionnel `21c14f1` (`Add Streamlit matching frontend`)
a été poussé sur `origin/feature/frontend-streamlit-v1` le 11 décembre 2026,
après présentation des changements et de leurs validations. La branche est
basée sur `feature/api-cv-upload-v1` au commit `dd972ec` ; fusionner d'abord la
PR d'upload, puis ouvrir la PR frontend vers `main` sans fusion automatique.

Révision visuelle du 11 décembre 2026 :

- audit de `frontend_prototype.zip` fourni par l'utilisateur ;
- adaptation du prototype au package `ematching.frontend`, sans recopier ses
  imports racine ni son fichier de dépendances séparé ;
- ajout d'un accueil institutionnel, d'une navigation latérale, de cartes de
  parcours, d'un état de l'API et d'une page de résultats conservée en session ;
- remplacement des onglets initiaux par des pages dédiées pour le profil, le
  texte du CV et l'upload PDF/DOCX ;
- ajout de composants réutilisables pour les indices, compétences, alertes et
  détails explicables ;
- ajout d'un thème CSS responsive avec contrastes, focus clavier et réduction
  des animations ;
- CSS local inclus explicitement dans le package Python ;
- avertissements du vrai moteur conservés au lieu d'être remplacés par un
  message fabriqué ;
- prévalidation PDF alignée sur la signature stricte du backend et validation
  structurelle minimale des DOCX ;
- maintien du client HTTP testé, du contrat FastAPI et de l'absence de logique
  de matching dans le frontend.

Validation de cette révision :

- 120 tests collectés ;
- 118 tests réussis et 2 intégrations PostgreSQL explicitement ignorées ;
- 10 tests frontend réussis ;
- Ruff réussi ;
- Black : 54 fichiers conformes ;
- dataset : 300 profils, 150 offres et 1 742 paires, aucun problème ;
- parsing : 48/48 champs corrects, avec refus attendu du CV scanné ;
- `git diff --check` réussi ;
- wheel Python construit avec succès et présence du CSS et des trois modules
  frontend confirmée dans le paquet.

Le nouveau smoke test manuel n'a pas été exécuté : l'autorisation de démarrage
FastAPI a expiré. Le smoke test de la première version reste documenté séparément
et ne doit pas être attribué à cette révision visuelle.

Prochaine tranche recommandée après fusion du frontend : instrumentation MLflow
dans une branche distincte.

## Phase 8 — Compatibilité API avec le moteur rule-semantic-v2

Branche locale : `feature/api-engine-v2`, créée depuis `origin/main` au commit
de fusion du frontend `dbe2039`.

Source du moteur v2 examinée : branche distante `feature/p2-gold-eval`, commits
`86287bc` et `0fcb07f`. Le moteur existant `Recommender` a été conservé ; aucun
second moteur de matching n'a été ajouté.

Travail réalisé :

- intégration du calcul v2 en deux temps : pertinence métier puis modulation par
  le contexte ;
- règles de contexte configurables dans `config/business_rules.toml` : ville,
  diplôme, niveau du poste et contrat souhaité ;
- pondérations a priori utilisées par défaut, avec pondérations apprises
  disponibles uniquement via un `weights_path` explicite ;
- `ENGINE_VERSION` passé de `rule-semantic-v1` à `rule-semantic-v2` dans les
  réponses et dans la persistance ;
- ajout de `contract_preference` au profil HTTP, converti au format `|` attendu
  par le domaine ;
- exposition de `relevance`, `context` et des composantes `location`,
  `education`, `level` et `contract` dans la réponse explicable ;
- contrat API et tests mis à jour ;
- test d'intégration API avec le vrai `Recommender`, des offres minimales
  injectées et `model=None`, prouvant que les quatre règles modifient le score.

Validations exécutées le 14 décembre 2026 :

- 128 tests collectés ;
- 126 tests réussis et 2 intégrations PostgreSQL explicitement ignorées ;
- 25 tests API réussis ;
- Ruff réussi ;
- Black : 54 fichiers conformes ;
- dataset : 300 profils, 150 offres et 1 742 paires, aucun problème ;
- parsing : 48/48 champs corrects, avec refus attendu du CV scanné ;
- `git diff --check` réussi.

Composants simulés ou temporaires : le test d'intégration API injecte deux
offres minimales contrôlées, mais utilise le vrai calcul du `Recommender`. Les
autres tests API gardent leurs faux moteur et repository. Aucun test n'a
téléchargé Qwen ni PyTorch.

Limites et décisions ouvertes : la force de contexte α reste provisoirement
fixée à 0,3 et les poids des nouvelles règles restent à valider en équipe. Une
prochaine phase devra normaliser les noms de villes et les types de contrat. Le
comportement avec Qwen3 et le cas de la comptable de Fès n'ont pas été rejoués
dans cette phase ; aucune conclusion de qualité du classement n'est revendiquée
sans cette validation.

Prochaine tâche recommandée : rejouer avec Qwen3 la validation des
recommandations et le cas de la comptable de Fès, puis faire valider les poids
de contexte par l'équipe avant toute fusion officielle.

## Phase 9 — Environnement Python reproductible

Branche : `feature/cicd-azure`, depuis `main` au commit `d011339`.

Travail réalisé :

- `pyproject.toml` reste la source principale des dépendances ;
- support explicite de Python 3.11 et 3.12 ;
- versions directes figées sur la baseline validée ;
- NumPy 2.4.6 et SciPy 1.17.1 retenus, car les versions de la baseline Python
  3.12 exigent Python 3.12 ;
- SciPy déclaré explicitement pour `scripts/evaluate_gold.py` ;
- `requirements.txt` de production et `requirements-dev.txt` pour les tests,
  la qualité et le frontend, générés avec pip-tools 7.5.2 sous Python 3.11 ;
- extra `nlp` conservé hors des verrous légers ;
- ressources minimales du `Recommender` incluses dans le wheel ;
- documentation complète dans `docs/environment.md` ;
- artefacts locaux de couverture, construction et environnements ajoutés au
  `.gitignore`.

Validations exécutées le 17 décembre 2026 sur macOS Intel :

- environnement de production Python 3.11.13 isolé : installation du verrou,
  construction et installation du wheel, `pip check` réussi ;
- wheel testé hors du dépôt avec ses ressources runtime ;
- Uvicorn démarré en `EMATCHING_MODEL=none` sans PostgreSQL ;
- `/health`, `/ready`, `/docs` et une prédiction synthétique ont retourné 200 ;
- environnement de développement Python 3.11.13 isolé : `pip check` réussi ;
- 126 tests réussis et 2 intégrations PostgreSQL explicitement ignorées ;
- Ruff et Black réussis ;
- dataset valide : 300 profils, 150 offres et 1 742 paires ;
- parsing : 48/48 champs corrects, scan sans texte refusé comme prévu ;
- évaluations sans embeddings cohérentes avec la baseline ;
- absence confirmée de PyTorch, Sentence Transformers et Transformers.

Limites : Linux n'est pas disponible localement et devra être validé dans
GitHub Actions. Sur ce Mac Intel, `cryptography` a été compilé avec le toolchain
Rust local. Qwen et PostgreSQL n'ont pas été testés dans cette phase.

## Phase 10 — Préparation de l'API pour la production

Branche : `feature/cicd-azure`, après le commit reproductible `893df88`.

Travail réalisé :

- lanceur POSIX `deployment/startup.sh` pour le point d'entrée
  `ematching.api.app:app`, sans rechargement automatique ;
- écoute sur `0.0.0.0`, port et niveau de logs configurables, journaux d'accès
  activés et arrêt propre avec propagation des signaux et du code de sortie ;
- smoke tests HTTP autonomes dans `deployment/smoke_tests.py`, avec URL et
  délais configurables, profil synthétique et validation des recommandations ;
- guide d'exploitation et commandes préparatoires de CI Linux dans
  `docs/production.md` ;
- aucun changement du moteur, de `api/app.py`, de PostgreSQL ou de `/metrics`.

Validations exécutées le 18 décembre 2026 :

- wheel installé avec le verrou de production dans un environnement Python
  3.11.13 propre, puis API démarrée hors du dossier source ;
- `/health`, `/ready`, `/docs` et la prédiction synthétique ont répondu 200 ;
- recommandations non vides, ordonnées et scores compris entre 0 et 1 ;
- arrêt Uvicorn propre confirmé, puis smoke test négatif avec code de sortie 1 ;
- 126 tests réussis et 2 intégrations PostgreSQL ignorées ;
- Ruff, Black, syntaxe POSIX et `git diff --check` réussis.

Constat à coordonner : `GET /` est absent. Son ajout éventuel doit être discuté
avec Malak, responsable de `api/app.py` et de Prometheus, avant modification.

## Phase 11 — Premier pipeline d'intégration continue

Branche : `feature/cicd-azure`, après le commit de déploiement `4ac108b`.

Travail réalisé :

- workflow `.github/workflows/ci.yml` pour les push de la branche DevOps et de
  `main`, les pull requests vers `main` et les lancements manuels ;
- jobs Linux Python 3.11 `quality` et `tests` parallèles, suivis du job
  `production-smoke` ;
- environnement virtuel isolé et propre créé dans chaque job ;
- installation des verrous de développement et de production, sans Qwen ni
  PyTorch dans le smoke test ;
- rapports Coverage XML et JUnit XML, ainsi que logs Uvicorn, publiés comme
  artefacts lorsqu'ils existent ;
- installation du wheel et exécution de l'API hors du dépôt ;
- documentation dans `docs/ci.md`.

Validations locales du 18 décembre 2026 :

- syntaxe YAML valide et `git diff --check` réussi ;
- environnement Python 3.11.13 propre avec `requirements-dev.txt` et
  `pip check` réussis ;
- 126 tests réussis, 2 intégrations PostgreSQL ignorées, rapports Coverage XML
  et JUnit XML générés, couverture indicative de 78 % sans seuil bloquant ;
- Ruff et Black réussis ;
- wheel construit et présence des sept ressources runtime confirmée ;
- environnement de production installé hors du dépôt sans Streamlit,
  PyTorch, Transformers ni Sentence Transformers ;
- un premier essai non éditable des jobs de développement a correctement
  révélé l'absence des jeux de test installés ; `quality` et `tests` utilisent
  donc l'installation éditable, tandis que `production-smoke` conserve le wheel.

Limite : la syntaxe et les commandes peuvent être validées localement, mais la
compatibilité Linux et le statut du pipeline exigent une exécution réelle sur
GitHub Actions. SonarQube, MLflow, JMeter et Azure restent hors de cette phase.

## Phase 12 — Préparation du déploiement continu Azure

Branche : `feature/cicd-azure`, depuis le pipeline CI validé au commit
`c99cec2`.

Travail préparé :

- constructeur `deployment/build_azure_package.sh` produisant un ZIP minimal ;
- wheel installé par Oryx depuis le verrou de production placé à la racine ;
- workflow réutilisable avec packaging, connexion OIDC, déploiement App Service
  et smoke tests distants ;
- installation et smoke test du ZIP exact avant sa publication comme artefact ;
- appel du workflow seulement après `quality`, `tests` et `production-smoke` ;
- déploiement désactivé par défaut, limité aux push sur `main` et conditionné
  par `AZURE_DEPLOY_ENABLED=true` ;
- documentation de la construction Oryx, du démarrage, des secrets, des
  variables et de la future identité fédérée.

Limites : aucune ressource, identité, autorisation ou valeur GitHub n'a été
créée. Le quota App Service F1 institutionnel est nul et bloque tout déploiement
réel. SonarQube, MLflow et JMeter restent réservés à leurs phases respectives.

Validations locales exécutées le 20 décembre 2026 :

- ZIP de 124 854 octets contenant exactement le verrou de production, le wheel
  `ematching_anapec-0.1.0-py3-none-any.whl` et le lanceur de production ;
- présence des sept ressources runtime contrôlée dans le wheel ;
- installation du ZIP hors du dépôt dans un environnement Python 3.11.13
  neuf, `pip check` réussi et ressources chargées depuis le préfixe installé ;
- absence de Streamlit, PyTorch, Transformers et Sentence Transformers dans
  cet environnement de production ;
- API en mode léger démarrée depuis l'archive : `/health`, `/ready`, `/docs` et
  la prédiction synthétique ont réussi ; smoke test arrêté : code 1 attendu ;
- environnement de développement Python 3.11.13 neuf : `pip check`, Ruff et
  Black réussis ; 126 tests réussis, 2 intégrations PostgreSQL ignorées et
  couverture indicative de 78 % ;
- syntaxe YAML analysée, syntaxe POSIX contrôlée et `git diff --check` réussi.

La validation YAML locale ne remplace pas l'exécution GitHub Actions. Le job de
déploiement n'a pas été exécuté et aucune réussite Azure n'est revendiquée.

## État de livraison GitHub

Branches publiées le 8 décembre 2026 :

- `feature/backend-api-v1` au commit `2a8840a` ;
- `feature/db-schema-validation` à partir du commit `9155ab6`.

Les PR ont ensuite été créées manuellement et fusionnées dans cet ordre :

- PR #4 `feature/backend-api-v1`, commit de fusion `9cd78f6` ;
- PR #5 `feature/db-schema-validation`, commit de fusion `ed0830b`.
