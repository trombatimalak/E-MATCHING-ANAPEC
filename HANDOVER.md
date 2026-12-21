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
## Phase 13 — MLOps / MLflow
Branche : `feature/mlops-mlflow`, créée depuis `main` au commit `d011339`.
Livraison : travail commité sur `feature/mlops-mlflow` le 20 décembre 2026,
poussé le 20 décembre 2026 ; la PR vers `main` est à ouvrir, sans fusion
automatique, après l'ajout par Safia de l'extra `mlops` et du job CI.
Responsable : partie Machine Learning et MLOps. Documentation détaillée :
`docs/mlops.md`.

Travail réalisé :

- `scripts/build_validation_grid.py` : jeu de validation `data/processed/val_grid.csv`,
  20 % des profils train (42/210, graine 42, stratifié par métier visé) croisés
  avec les 102 offres train ; réutilise `assign_split` et `silver_label` de
  `build_pairs.py`. `pairs.csv` et `test_grid.csv` non régénérés (sha256
  identiques avant et après) ;
- `scripts/build_pairs.py` : `assign_split` accepte `share` et `held_out`
  (valeurs par défaut inchangées ; le tirage par défaut redonne exactement les
  splits de `pairs.csv`) ;
- `src/ematching/model_selection.py` (sans MLflow, FastAPI ni PostgreSQL) :
  `load_grid`, `validate_grid`, `evaluate_engine` (ex-`run()` de
  `evaluate_matching.py`), `max_precision_at_k`, `learn_relevance_weights`
  (avec exclusion de profils), `select_best` (égalité : ordre de déclaration),
  `check_threshold`, `load_validation_config` (refuse les métriques inconnues) ;
- `scripts/evaluate_matching.py` et `scripts/tune_weights.py` importent ces
  fonctions ; sorties identiques avant et après (vérifié par `diff`) ;
- `ml_ranker.save_weights` : paramètre optionnel `title` (en-tête par défaut
  inchangé) ;
- `config/validation.toml` : sélection sur NDCG@5 en validation, seuil
  NDCG@5 ≥ 0,60 sur le test (**seuil retenu par l'équipe**) ;
- `scripts/train_and_select.py` : configurations comparées à l'α de production
  (`config/business_rules.toml`), runs informatifs pour les autres α (jamais
  retenus), poids appris sur le train **sans les 251 paires des profils de
  validation** (1 003 paires), un run MLflow par configuration, une seule
  évaluation sur le test (run `final_test`), codes de sortie 0 / 1 / 2 alignés
  sur `performance/check_results.py`, sorties `selected_config.json`,
  `metrics.json` et `selected_weights.toml` ; MLflow importé seulement dans
  `MlflowTracker`, option `--no-mlflow` ;
- `scripts/evaluate_gold.py` : option `--mlflow` (désactivée par défaut,
  affichage identique avec et sans l'option) ; un run `gold_100` par
  configuration ;
- `scripts/export_mlflow_runs.py` : export des runs dans
  `reports/mlflow_runs.csv` ;
- `tests/test_model_selection.py` : 30 tests sans Qwen, PyTorch, réseau ni
  MLflow (faux tracker injecté, sorties dans `tmp_path`) ; un seul test utilise
  le vrai MLflow et est ignoré s'il n'est pas installé ;
- `.gitignore` : `mlflow.db`, `mlruns/`, `mlartifacts/` ;
- versionnés comme preuves : `models/` (référence `none`, reproductible par la
  CI), `reports/qwen3/` (comparaison none / Qwen3), `reports/mlflow_runs.csv` ;
- `docs/mlops.md` et section MLOps du `README.md`.

Aucun changement de `config/matching.toml`, `config/business_rules.toml`,
`config/matching_learned_*.toml`, du `Recommender`, de l'API, de
`pyproject.toml`, des workflows ni des fichiers `requirements*.txt`.

Validations exécutées le 20 décembre 2026 (poste Windows, Python 3.14.2,
MLflow 3.18.2 installé dans le `.venv` local seulement, torch 2.15.0+cpu) :

- MLflow : le stockage par fichier (`./mlruns`) est refusé par MLflow 3.18 ;
  stockage retenu `sqlite:///mlflow.db`, artefacts dans `mlruns/` ;
- `train_and_select.py --models none --context-strengths 0` : validation
  (42 profils × 102 offres, P@5 maximale possible 0,633) — recouvrement α=0,3
  NDCG@5 0,717 ; règles a priori α=0,3 **0,746** ; règles apprises α=0,3
  0,691 ; runs informatifs α=0 : 0,720 / 0,756 / 0,748. Retenue : règles a
  priori, α=0,3. Test : P@5 0,229, R@5 0,871, MRR 0,623, NDCG@5 0,656 ;
  **code de sortie 0** ;
- échec volontaire (seuil NDCG@5 0,99, sorties temporaires) :
  `NDCG@5 = 0.656 < seuil minimal 0.99`, **code de sortie 1**, `models/`
  inchangé ;
- code de sortie 2 vérifié par les tests (configuration absente, TOML
  invalide, métrique inconnue, grille absente, incomplète, label ou colonne
  invalide, validation = test) ;
- le code final reproduit `models/` à l'identique (hors date, git et temps) ;
- `train_and_select.py --models none qwen3-0.6b --context-strengths 0
  --output-dir reports/qwen3` (572 s) : Qwen3 a priori α=0,3 NDCG@5
  validation 0,761 (≈ 1,98 s/profil) contre 0,746 pour les règles a priori
  (≈ 0,003 s/profil) ; Qwen3 appris 0,656. Retenue : Qwen3 a priori. Test :
  P@5 0,233, R@5 0,896, MRR 0,616, NDCG@5 0,690, identiques à P2 ; code 0 ;
- `evaluate_gold.py --mlflow` puis `--models qwen3-0.6b --mlflow` : règles sans
  contexte Spearman 0,397, règles + contexte 0,374, recouvrement 0,464 ;
  Qwen3 a priori 0,512, + contexte 0,460, appris 0,408, appris + contexte
  0,344 ; chiffres Qwen3 identiques à P2 ;
- `pip install -e ".[nlp]"` : 6,8 s, sans téléchargement (torch et le modèle
  Qwen3 étaient déjà présents) ; durée d'un téléchargement non mesurée ;
- pytest : 153 tests réussis et 3 ignorés (Streamlit absent de ce `.venv`,
  2 intégrations PostgreSQL) ; simulation sans MLflow : 152 réussis,
  4 ignorés ;
- Ruff réussi (y compris `--target-version py311`) ; Black : 60 fichiers
  conformes ; dataset : 300 profils, 150 offres, 1 742 paires, aucun
  problème ; `git diff --check` réussi.
- Python 3.12.15 (environnement temporaire `.venv312`, ignoré par git et
  supprimé après le test, avec `-e ".[dev]"`, scipy et `mlflow==3.18.2`) :
  pytest 153 réussis et 3 ignorés (le test du vrai MLflow passe) ;
  `train_and_select.py --models none --no-mlflow` vers un dossier temporaire : même configuration retenue
  et mêmes métriques que `models/` (NDCG@5 validation 0,746, test 0,656),
  **code de sortie 0**, `models/` inchangé.
- Vérifié en Python 3.11 (version de la CI) sur une copie propre de la
  branche (exécution de Soukaina) : 152 tests réussis, 4 ignorés sans
  MLflow ; `train_and_select.py --models none` : code 0 avec le seuil 0,60,
  code 1 avec un seuil de 0,99, code 2 avec une configuration invalide.

Cas `cv_03_comptable.pdf` (comptable, 5 ans, Fès) avec Qwen3, vrai
`Recommender`, poids a priori, α = 0,3 — **le résultat de P2 n'est pas
reproduit** :

- sans préférence de contrat : 1. assistant comptable — Agadir, Intérim
  (0,47) ; 2. comptable — Agadir, Stage (0,46) ; 3. assistant comptable —
  Marrakech, CDI (0,46) ; 4. expert-comptable — Fès, CDD (0,43) ;
  5. comptable — Tanger, CDI (0,41) ;
- hypothèse testée : le résultat de P2 aurait été obtenu avec une préférence de
  contrat. Avec `contract_preference="CDI|CDD"` ajouté au profil extrait
  (`recommend_profile`) : 1. assistant comptable — Marrakech, CDI (0,50) ;
  2. assistant comptable — Agadir, Intérim (0,46) ; 3. comptable — Agadir,
  Stage (0,45) ; 4. comptable — Tanger, CDI (0,45) ; 5. expert-comptable —
  Fès, CDD (0,43). **Hypothèse non confirmée** ;
- l'expert-comptable de Fès a un contexte parfait (1,00) mais une pertinence
  de 0,43 (1 compétence requise sur 6 reconnue) ;
- le calcul du score n'a pas changé depuis le commit P2 `0fcb07f` (seuls des
  commentaires et le formatage diffèrent dans `semantic.py`, `features.py` et
  `prediction.py`). Le commentaire de `config/business_rules.toml` indique
  qu'il faut α ≥ 0,6 pour qu'un senior de Fès ne reçoive plus d'abord un
  poste d'assistant à Agadir. Aucune correction n'a été faite (hors périmètre
  MLOps).

Composants simulés ou temporaires : les tests utilisent un faux tracker MLflow ;
la vérification du cas de Fès a utilisé un script temporaire hors dépôt ;
`mlflow.db` et `mlruns/` sont locaux et non versionnés.

Limites et décisions ouvertes :

- seuil NDCG@5 ≥ 0,60 : seuil retenu par l'équipe (valeur inchangée) ;
- choix none / Qwen3 pour la production : décision d'équipe.
  `docs/azure_deployment.md` (Safia) indique que `EMATCHING_MODEL=none` n'est
  pas définitif ; Qwen3 gagne +0,015 de NDCG@5 en validation (42 profils), est
  de l'ordre de 700 fois plus lent, et torch est exclu de l'image de production
  actuelle ;
- α et les poids de contexte restent des décisions métier : les labels
  provisoires ignorent le contexte ;
- les offres de validation sont des offres train (pas de fuite de profil, mais
  validation non indépendante côté offres) ;
- dépendance `mlflow` à transmettre à Safia (extra `mlops`, verrou séparé,
  jamais dans `requirements.txt`) ; validé en Python 3.11, 3.12 et 3.14 ;
- `git fetch` a échoué (certificat SSL) : les branches d'Imane et de Safia ont
  été lues dans les références distantes locales (`feature/cicd-azure` au
  commit `f870f63`, `feature/quality-performance` au commit `1f0609e`) ;
- le cas de la comptable de Fès est à revoir avec Malak.

Mise à jour du 20 décembre 2026 (commit séparé, après le push) :

- statut du seuil : « seuil retenu par l'équipe » dans `config/validation.toml`,
  `docs/mlops.md`, `HANDOVER.md` et le champ `status` écrit par
  `scripts/train_and_select.py` ; valeur NDCG@5 ≥ 0,60 inchangée ;
- `models/` régénéré avec `train_and_select.py --models none
  --context-strengths 0` (code 0) : configuration, poids, α et toutes les
  métriques identiques ; seuls `date`, `git_commit`, `status` et les temps
  mesurés changent ;
- `reports/qwen3/selected_config.json` : seule la valeur de `status` a été
  remplacée, Qwen3 n'a pas été relancé ;
- `reports/mlflow_runs.csv` n'a pas été réexporté : il reflète les runs du
  premier commit ; la régénération de `models/` a ajouté un nouveau jeu de
  runs (dont un second `final_test`) dans l'expérience locale
  `ematching-selection`.

Prochaine tâche recommandée : transmettre à Safia l'extra `mlops` et le job CI
`model-selection` décrits dans `docs/mlops.md` ; en parallèle, revoir avec
Malak le cas de Fès et la valeur de α.

### Validation de l'intégration MLOps

Branche d'intégration : `integration/cicd-quality-mlops`, fusion du commit
MLOps `2f29f89` sur la base qualité et CI `1fad6eb`.

Validations exécutées le 20 décembre 2026 :

- extra `mlops` ajouté dans `pyproject.toml` et verrou dédié
  `requirements-mlops.txt` généré sous Python 3.11.13 ; les verrous production
  et développement existants restent inchangés ;
- environnement `.venv-mlops` : MLflow 3.18.2, `pip check` réussi, sans
  Streamlit, PyTorch, Transformers ni Sentence Transformers ;
- sélection exécutée avec MLflow actif, une base SQLite, les artefacts et les
  sorties placés sous un répertoire temporaire : quatre runs terminés ;
- configuration retenue : règles a priori, modèle `none`, α = 0,3 ; NDCG@5
  validation 0,745883 et test 0,656331 ; seuil test NDCG@5 ≥ 0,60 atteint et
  code de sortie 0 ;
- empreintes des preuves versionnées dans `models/` et `reports/` identiques
  avant et après la validation ;
- suite complète `.venv-mlops` Python 3.11.13 : 172 tests réussis et 3
  ignorés, dont les 30 tests de sélection réussis ;
- environnement de développement Python 3.12.10 avec Streamlit : 174 tests
  réussis et 3 ignorés ; MLflow absent et son test d'intégration explicitement
  ignoré ;
- Ruff, Black, `pip check` et `git diff --check` réussis.

Composants temporaires : la base SQLite MLflow, ses artefacts et les sorties de
sélection ont été créés hors du dépôt puis supprimés. Les avertissements macOS
de PyArrow concernant la lecture des tailles de cache CPU n'ont pas affecté le
calcul ni le code de sortie. Qwen3, PyTorch et PostgreSQL n'ont pas été lancés.

### Automatisation CI/CD consolidée

Préparation et validation locale réalisées le 20 décembre 2026 sur
`integration/cicd-quality-mlops` :

- le workflow CI conserve `quality`, `tests` et `production-smoke`, puis ajoute
  les barrières obligatoires `sonarqube`, `performance` et `model-selection` ;
- le packaging Azure réutilisable dépend du succès des six validations. Un job
  en échec ou ignoré empêche donc le packaging et le déploiement ;
- SonarQube télécharge `coverage.xml` et `pytest-report.xml`, utilise tout
  l'historique Git et attend réellement la Quality Gate. L'URL HTTPS du serveur
  (`SONAR_HOST_URL`) et le jeton (`SONAR_TOKEN`) restent à configurer dans
  GitHub ; sans eux le job échoue explicitement ;
- JMeter 5.6.3 démarre le backend verrouillé avec `EMATCHING_MODEL=none`, limite
  strictement les requêtes à `http://127.0.0.1:8000`, puis impose un taux
  d'erreur maximal de 1 % et un P95 maximal de 500 ms ;
- la sélection MLflow utilise `requirements-mlops.txt`, une base SQLite et des
  sorties sous `RUNNER_TEMP`. Les codes 1 ou 2 et un test NDCG@5 sous 0,60 font
  échouer le job ;
- l'artefact Azure transporte le ZIP et son SHA-256. Le checksum est revérifié
  après téléchargement et avant toute authentification Azure ; le déploiement
  reste limité à un push sur `main` avec `AZURE_DEPLOY_ENABLED=true`.

Validations locales de cette préparation :

- suite complète : 174 tests réussis, 3 ignorés ;
- Ruff, Black et `git diff --check` réussis ;
- tests JMeter sur l'API locale : 200 requêtes, 0 erreur, P95 14 ms ; rapports
  JTL, HTML et log API générés dans un répertoire temporaire puis supprimés ;
- sélection MLflow sur Python 3.11 : configuration « règles a priori
  alpha=0.3 » retenue sur la validation, NDCG@5 test 0,656 (seuil 0,60
  satisfait) ; métriques, configuration, poids, base SQLite et journal générés
  dans un répertoire temporaire puis supprimés ;
- paquet Azure : ZIP construit avec le verrou, le wheel et le lanceur attendus ;
  ressources runtime du wheel présentes et checksum SHA-256 vérifié. Le ZIP et
  son empreinte ont été générés sous `/tmp` puis supprimés ; aucun déploiement
  Azure n'a été tenté ;
- tests API smoke locaux : `/health`, `/ready`, `/docs` et prédiction réussis.

Validation GitHub Actions du commit `c362a28` :

- exécution PR #11 (`pull_request`) : échec global uniquement parce que la
  configuration SonarQube est absente ;
- exécution manuelle (`workflow_dispatch`) : même résultat ;
- `quality`, `tests`, `production-smoke`, `performance` et `model-selection`
  ont réussi ; Pytest a compté 174 réussis et 3 ignorés, avec 82 % de couverture
  (arrondie par Coverage) ;
- JMeter CI : 200 requêtes, 0 erreur, moyenne 4,04 ms, P95 5 ms ;
- MLflow CI : règles a priori `alpha=0.3` retenues ; NDCG@5 validation 0,746,
  test 0,656, seuil 0,60 atteint ;
- la Quality Gate n'a pas été analysée : l'étape de configuration a échoué car
  `SONAR_HOST_URL` et `SONAR_TOKEN` sont absents. L'API GitHub indique
  actuellement zéro variable et zéro secret Actions configurés dans le dépôt ;
- `continuous-deployment` et le packaging Azure ont été ignorés par la barrière
  obligatoire SonarQube. Aucun artefact ZIP Azure CI n'a donc été publié et
  aucun déploiement Azure n'a été tenté.

Artefacts réellement publiés par l'exécution PR, conservés 14 jours :

- `test-reports` : Coverage XML et rapport JUnit, 8 791 octets ;
- `production-smoke-logs` : log API, 382 octets ;
- `performance-reports` : JTL, rapport HTML et log API (120 fichiers),
  1 045 224 octets ;
- `model-selection` : 11 fichiers de métriques, configuration, poids, journal
  et sorties MLflow/SQLite, 31 887 octets.

Livraison GitHub : commit `c362a28` poussé sur
`integration/cicd-quality-mlops` ; PR brouillon #11 ouverte vers `main`.
La PR #9 de qualité/performance existe toujours et recouvre une partie de
l'historique de cette branche : coordonner leur examen avant toute fusion.

Blocages et suite : configurer `SONAR_HOST_URL` en HTTPS, ajouter le secret
`SONAR_TOKEN` et créer/affecter le Quality Gate documenté, puis relancer le
workflow pour obtenir une analyse SonarQube réelle et permettre le packaging.
La configuration Azure (activation explicite, nom/URL App Service et secrets
OIDC) reste hors de portée tant qu'aucun déploiement réel n'est autorisé. Le
workflow ne démarre pas sur un push de cette branche ; une PR vers `main` ou un
déclenchement manuel est nécessaire. Le déploiement Azure réel n'a pas été
exécuté et ne doit pas l'être dans cette phase.

## État de livraison GitHub

Branches publiées le 8 décembre 2026 :

- `feature/backend-api-v1` au commit `2a8840a` ;
- `feature/db-schema-validation` à partir du commit `9155ab6`.

Les PR ont ensuite été créées manuellement et fusionnées dans cet ordre :

- PR #4 `feature/backend-api-v1`, commit de fusion `9cd78f6` ;
- PR #5 `feature/db-schema-validation`, commit de fusion `ed0830b`.

## Phase 14 — Intégration du monitoring (phase 1)

Branche de travail locale : `integration/cicd-quality-mlops-monitoring`, créée
depuis `integration/cicd-quality-mlops` au commit `35c42ff`. La dernière
référence distante a été récupérée avec `git fetch --prune origin`.
`origin/feature/monitoring` était au commit `f8b9ab5`, basé sur `d011339`.
La fusion normale sans conflit est le commit `2ac3c52`. Les branches `main`,
`integration/cicd-quality-mlops` et `feature/monitoring` n'ont pas été
modifiées.

### Cause et correction des dépendances

La collecte initiale des tests de monitoring échouait explicitement avec
`ModuleNotFoundError: No module named 'psutil'`. `metrics.py` importe
`psutil` et `prometheus_client` au niveau module ; l'application les importe
au démarrage. Aucun n'était déclaré dans le manifeste principal ni dans les
verrous, donc le conteneur de production ne pouvait pas charger le module.

Ajouts dans `pyproject.toml` :

- `prometheus-client==0.27.0` pour l'exposition `/metrics` ;
- `psutil==7.2.2` pour la mesure mémoire du processus.

`requirements.txt`, `requirements-dev.txt` et `requirements-mlops.txt` ont été
régénérés sous Python 3.11.16 avec pip-tools 7.5.2. Les versions déjà validées,
notamment celles de Psycopg, n'ont pas été modifiées.

Psycopg reste `psycopg[binary]==3.3.10`. La variante binaire fournit des roues
Python 3.11 Windows x64 et Linux manylinux x86_64 et n'exige pas `libpq`
système. Elle a été chargée avec l'implémentation `binary` dans le conteneur
Linux. Le blocage Smart App Control signalé sur Windows n'a pas été reproduit
sur cette machine macOS ; aucune protection n'a été désactivée ou contournée.
Une validation autorisée par l'équipe IT reste nécessaire pour Windows.

### Validation ciblée réellement exécutée

- Compose a d'abord refusé les montages depuis `Desktop`
  (`operation not permitted`). La copie de la configuration de test sous
  `/tmp/ematching-monitoring-validation/` a permis de démarrer la stack avec un
  nom de projet Docker isolé. Aucun conteneur appartenant à un autre projet
  n'a été arrêté.
- API dans un conteneur Linux/Python 3.11.16 : installation depuis le manifeste
  corrigé, démarrage Uvicorn et `pip check` réussis.
- Smoke tests avec données fictives : `/health`, `/ready`, `/docs` et
  `/api/v1/matching/predict` réussis ; trois recommandations retournées.
- `GET /metrics` : 200, exposition valide, compteur de matching incrémenté.
- Prometheus : `ematching-api` est **UP** sur
  `http://host.docker.internal:8000/metrics`. La requête PromQL
  `ematching_matchings_total{engine="rule-semantic-v2"}` a retourné `1`.
- Tests ciblés `tests/test_metrics.py` et `tests/test_api.py` : 30 réussis.
  `pip check`, Ruff ciblé et Black ciblé réussis. Une dépréciation de
  Starlette TestClient/httpx demeure sans lien avec cette modification.
- Le test initial attendait `/docs` comme label de route ; les métriques
  classent ce chemin spécial `unmatched`. Le test est maintenant fondé sur
  `/health`, route d'API stable.
- Grafana `/api/health` répond avec `database: ok`, mais la requête de métriques
  via Grafana et le dashboard ne sont pas encore validés.

Les commandes, extraits de sortie et preuves machine sont conservés dans
`docs/evidence/monitoring-integration/phase-1.md`. Les validations complètes
JMeter, MLflow, Grafana, le package Azure et son SHA-256, GitHub Actions, ainsi
que le rapport `docs/rapport_integration_monitoring.tex`, sont reportés à la
phase 2 sur instruction de l'équipe. Aucun package Azure ni déploiement n'a
été effectué dans cette phase.

Prochaine tâche : phase 2 des validations reportées, puis compléter les
preuves Grafana et le rapport LaTeX avant toute publication de la branche.

## Phase 15 — Finalisation des preuves et livrables Safia

Date de validation : 20 décembre 2026. Branche :
`integration/cicd-quality-mlops-monitoring`. Le commit de correction applicatif
`f10872a` est publié sur cette branche. Les livrables de cette phase sont
publiés dans un commit documentaire ultérieur de la même branche. `main`,
`feature/monitoring` et les branches de consolidation n'ont pas été modifiées.

### Résultats locaux sur la version intégrée

- Environnement propre Python 3.11.13 : `pip check` sans dépendance cassée,
  Ruff réussi, Black indique 65 fichiers inchangés.
- Suite Pytest complète : 179 réussis, 3 ignorés, 1 avertissement ; couverture
  82 %. Ces résultats concernent la branche intégrée locale ; ils ne sont pas
  un résultat GitHub Actions.
- MLflow, exécuté localement sans embeddings sur les données du projet :
  « règles a priori alpha=0.3 » retenue ; NDCG@5 de validation 0.746 et de test
  0.656, seuil du test 0.60 atteint. La sortie complète est conservée dans
  `docs/evidence/monitoring-integration/mlflow-selection.log`.

### Grafana et Prometheus — preuves réelles

Les services déjà lancés ont été réutilisés ; trois prédictions synthétiques
ont répondu HTTP 200 avec deux recommandations chacune. La datasource
Prometheus a répondu `status: OK`. Le dashboard provisionné
`ematching-prod` s'est rendu dans Grafana et comprend neuf panneaux. Les
requêtes exécutées depuis l'API Grafana ont retourné `min(up{job="ematching-api"})`
= 1 et `sum(ematching_matchings_total)` = 4. Le compteur comprend le smoke test
de phase 1 puis les trois prédictions synthétiques de cette phase. L'API
Prometheus a indiqué la cible `ematching-api` `health: up` sur
`http://host.docker.internal:8000/metrics`.

La capture réelle, les réponses JSON et le relevé des contrôles sont dans
`docs/evidence/monitoring-integration/`. Le panneau de taux d'erreur affiche
« No data » en l'absence de réponses HTTP 5xx dans ces requêtes ; ce n'est pas
un résultat d'erreur. L'environnement Docker local a résolu
`host.docker.internal` grâce à `host-gateway`. Ce constat ne garantit pas les
montages Docker Desktop depuis tous les répertoires ni les variations de
résolution entre systèmes. Aucun contournement de Windows Smart App Control
n'a été appliqué.

### Package Azure — validation locale, aucun déploiement

Le script `deployment/build_azure_package.sh` a généré localement un ZIP de
129 896 octets, contenant le verrou de production, le wheel et le lanceur.
Le ZIP a passé `unzip -t`. Empreinte SHA-256 :

```text
b26e0c887b1692035e3a9dac622e55d9d7e790a8343221e5ea2a4805fc0b03d7
```

Le checksum a été revérifié avec `shasum -a 256 -c`. Dans un environnement
isolé Python 3.11.13, `pip check` n'a signalé aucun conflit, les sept ressources
runtime du wheel étaient présentes, et les versions observées étaient
`psutil 7.2.2`, `prometheus-client 0.27.0` et `psycopg 3.3.10 (binary)`.
Depuis le package installé, `/health`, `/ready`, `/docs`, une prédiction
synthétique (trois recommandations) et `/metrics` ont réussi.

Un premier essai d'installation a été lancé depuis la racine du dépôt alors
que le verrou référence le wheel par chemin relatif. Il a échoué parce que le
wheel était absent de ce répertoire de travail. L'installation a ensuite été
exécutée depuis le répertoire extrait du ZIP, comme attendu pour ce chemin
relatif ; installation et smoke tests ont réussi. L'erreur de commande initiale
est archivée, sans modification ni contournement du package.

Le quota App Service F1 institutionnel documenté est nul dans les régions
examinées ; il bloque la création de l'instance Azure. Aucun service, identité
ou autre ressource Azure n'a été créé, aucun déploiement distant n'a été lancé
et `AZURE_DEPLOY_ENABLED` reste `false`.

Le rapport LaTeX `RAPPORT_FINAL_SAFIA.tex` a été compilé localement avec
`latexmk -pdf -interaction=nonstopmode -halt-on-error` ; le document est prêt
à être importé dans Overleaf avec son image référencée. La présentation de
huit diapositives et les notes orales sont dans `PRESENTATION_SAFIA.md`.

### GitHub Actions et blocages externes

Les contrôles locaux ci-dessus ne sont pas des validations GitHub Actions. Le
dernier run documenté avant cette branche, sur `c362a28`, a réussi pour
`quality`, `tests`, `production-smoke`, JMeter et MLflow ; il a échoué à l'étape
de configuration SonarQube avant analyse, car `SONAR_HOST_URL` et `SONAR_TOKEN`
n'étaient pas configurés. La Quality Gate n'a donc pas été évaluée et le
packaging conditionné par les jobs obligatoires a été ignoré. Aucun run
GitHub Actions n'est revendiqué pour le commit intégré `f10872a`. La
configuration du workflow n'inclut pas cette branche dans ses déclencheurs
automatiques de push ou de pull request ; un lancement manuel est requis.

Les preuves, les commandes et les limites sont détaillées dans
`docs/evidence/monitoring-integration/phase-2.md`. Le rapport Overleaf et les
notes de présentation sont `RAPPORT_FINAL_SAFIA.tex` et
`PRESENTATION_SAFIA.md`.

## Phase 16 — Revalidation finale et consolidation

Date : 20 décembre 2026 UTC. La revalidation applicative a été exécutée sur
`a551520` de `integration/cicd-quality-mlops-monitoring`. Les changements
apportés après ces contrôles sont limités à la documentation et aux preuves ;
aucun code de l'API ni workflow n'a été changé dans cette passe.

### État local et branchement sûr

- Branche de travail : `integration/cicd-quality-mlops-monitoring`.
- Avant cette mise à jour documentaire : `a551520`, synchronisée avec
  `origin/integration/cicd-quality-mlops-monitoring`.
- Après publication des preuves, seuls des commits documentaires ont été
  ajoutés ; le code applicatif testé reste identique à `a551520`.
- `main` (`d011339`), `feature/monitoring` (`f8b9ab5`) et les autres branches
  n'ont pas été modifiées.
- La branche dédiée contient la consolidation qualité/MLOps et le merge de
  monitoring (`2ac3c52`), puis les corrections runtime (`f10872a`) et les
  livrables antérieurs (`a551520`).
- PR #11 pointe toujours de `integration/cicd-quality-mlops` (`35c42ff`) vers
  `main`; PR #12 garde `feature/monitoring` comme tête vers `main`. PR #3
  (schéma DB), #9 (qualité/performance) et #10 (frontend) restent ouvertes
  séparément. La PR #13 d'Imane (`feature/sonarcloud-ci`, tête `ff7e9a5`) est
  également ouverte vers `integration/cicd-quality-mlops`; elle modifie
  `sonar-project.properties` et `.github/workflows/ci.yml`.
- Stratégie de consolidation recommandée : PR de la branche dédiée vers
  `integration/cicd-quality-mlops`, revue avant mise à jour de la tête de la
  PR #11. Cette PR intermédiaire n'a pas été créée ni fusionnée dans cette
  passe. Ne pas fusionner vers `main` sans revue des contributions distinctes.

### Résultats locaux finaux

- Python 3.11.13 : `pip check` réussi ; Ruff réussi ; Black : 65 fichiers
  inchangés.
- Pytest complet : **180 passés, 2 ignorés, 1 avertissement**, couverture
  **82 %** (1 778 statements, 313 non couverts). L'avertissement est une
  dépréciation Starlette TestClient/httpx.
- Sélection MLflow sans embeddings : « règles a priori alpha=0.3 » retenue ;
  NDCG@5 validation **0.746**, test **0.656**, seuil **0.60** atteint.
- JMeter 5.6.3 sur Java 17 local : **200 requêtes, 0 erreur**, moyenne
  **127,57 ms**, P95 **221 ms** ; taux d'erreur maximal 1 % et P95 maximal
  500 ms respectés. Les runs Actions historiques ont exécuté JMeter sur Java
  21.
- La sortie complète est archivée sous
  `docs/evidence/monitoring-integration/final-local-quality.txt`,
  `final-mlflow.txt`, `final-jmeter-output.txt` et
  `final-jmeter-results.jtl`.

### Monitoring Docker/Grafana

La stack Docker active a été réutilisée sans arrêter de conteneur. L'API a
répondu `{"status":"ok"}` à `/health`; Prometheus a signalé
`ematching-api` `up` sur `host.docker.internal:8000/metrics`, avec
`min(up{job="ematching-api"}) = 1` et
`sum(ematching_matchings_total) = 204` après le test JMeter. Les résultats
bruts sont dans `docs/evidence/monitoring-integration/final-prometheus-*` et
`final-monitoring-verification.txt`.

Les preuves Grafana réelles de la phase 2 restent : datasource `OK`, dashboard
`ematching-prod` à neuf panneaux, requête `up=1`, compteur `4` avant JMeter et
capture d'écran. La tentative de relecture de l'API Grafana sans
authentification pendant cette passe a répondu HTTP 401 ; les identifiants
n'ont pas été recherchés ni modifiés. Le compteur 204 est une lecture directe
Prometheus, pas une nouvelle valeur vérifiée via Grafana.

### Package Azure — validation locale uniquement

Le package final a été construit (ZIP **129 902 octets**), testé par
`unzip -t`, installé dans un venv Python 3.11.13 isolé et vérifié par
`shasum -a 256 -c` (**OK**). SHA-256 :

```text
112599461998d231f7e70edf0b9dc3663808c132f2aa3b5af90774a93a412b4d
```

`pip check` a réussi, 7/7 ressources runtime étaient présentes, et Psycopg
3.3.10 utilisait `binary`. Les smoke tests du package ont validé `/health`,
`/ready`, `/docs`, une prédiction synthétique et `/metrics` (14 familles
Prometheus valides). Le test local a utilisé le port 18473, ensuite libéré.
Aucune ressource Azure n'a été créée et aucun déploiement n'a été lancé ;
`AZURE_DEPLOY_ENABLED=false` reste inchangé. Les preuves sont les fichiers
`final-azure-*` dans le dossier d'évidence.

### GitHub Actions et blocages externes

Aucun run Actions n'existe pour la branche dédiée ; le code applicatif
sous-jacent est `a551520` et les commits suivants ne changent que les documents
et preuves. Les derniers runs disponibles sur la branche qualité, #5 et #6, ont été lancés sur
`35c42ff` de `integration/cicd-quality-mlops`. Ils ont réussi pour Quality,
Tests, Production smoke, JMeter et MLflow ; SonarQube a échoué avant analyse,
car `SONAR_HOST_URL` et `SONAR_TOKEN` n'étaient pas définis. L'analyse et la
Quality Gate n'ont pas été exécutées et la préparation du déploiement a été
ignorée. Le workflow contient `workflow_dispatch`, mais les outils GitHub
disponibles dans cette session étaient en lecture seule pour les exécutions ;
aucun dispatch n'a donc été effectué.

- Run #5 : https://github.com/trombatimalak/E-MATCHING-ANAPEC/actions/runs/50678945591
- Run #6 : https://github.com/trombatimalak/E-MATCHING-ANAPEC/actions/runs/50679111683
- Run #7 (PR #13, échec sans jobs) : https://github.com/trombatimalak/E-MATCHING-ANAPEC/actions/runs/50697164608
- Run #8 (PR #13, échec sans jobs) : https://github.com/trombatimalak/E-MATCHING-ANAPEC/actions/runs/50697393050
- PR #11 : https://github.com/trombatimalak/E-MATCHING-ANAPEC/pull/11
- PR #12 : https://github.com/trombatimalak/E-MATCHING-ANAPEC/pull/12
- PR #13 : https://github.com/trombatimalak/E-MATCHING-ANAPEC/pull/13

Actions manuelles restantes : configurer les paramètres SonarQube via le
gestionnaire de secrets/variables puis déclencher le workflow sur la branche
dédiée. La PR #13 propose les clés SonarCloud, mais son commit `60b7e9c`
avait imbriqué `pull_request` sous `push`. Son commit le plus récent
`ff7e9a5` déplace `branches` au niveau supérieur au lieu de l'imbriquer dans
`pull_request`; l'analyse trouve `pull_request: null` et un événement
`branches` invalide. Les runs #7 et #8 ont échoué sans aucun job. Faire
corriger et valider ce workflow avant de fusionner la PR #13 ; les paramètres
`SONAR_HOST_URL` (variable du dépôt) et `SONAR_TOKEN` (secret) restent aussi
nécessaires. Intégrer ensuite la base qualité mise à jour avant la PR de
monitoring, afin de préserver les contributions. Les outils GitHub de cette
session ne proposaient ni dispatch
Actions ni création de PR ; il reste à ouvrir la PR intermédiaire vers la
branche qualité et à la faire examiner avant toute mise à jour de la PR #11.
Obtenir l'attribution de quota App Service auprès de l'institution avant tout
déploiement autorisé ; faire valider Psycopg par l'équipe IT sur Windows sans
désactiver Smart App Control. Le sujet/grille originale du TP n'étant pas
présent dans le dépôt, la conformité à des exigences externes non documentées
reste à confirmer avec cette grille.

Le détail des commandes et fichiers de preuve est dans
`docs/evidence/monitoring-integration/phase-2.md`. Le rapport LaTeX et la
présentation ont été mis à jour avec les résultats finaux réels. Le rapport a
été recompilé en PDF local de 13 pages ; `final-latex-validation.txt` conserve
le journal de cette compilation.
L'audit du workflow de la PR #13 est dans
`docs/evidence/monitoring-integration/final-pr13-workflow-audit.txt`.

## Phase 17 — Audit final GitHub, Azure et OIDC

Date : 21 décembre 2026. Branche auditée :
`integration/cicd-quality-mlops-monitoring`, commit publié `149a545`. Le
worktree était propre et synchronisé au début de la phase. La référence locale
`backup/integration-monitoring-before-sonarcloud-20261221` protège cet état.

### GitHub et SonarCloud

Après `git fetch origin`, la tête de `feature/sonarcloud-ci` est `5bc423d`.
La PR #13 est ouverte, non brouillon et fusionnable vers
`integration/cicd-quality-mlops`. Elle contient quatre commits après la base
`35c42ff` et ne modifie que `.github/workflows/ci.yml` et
`sonar-project.properties`. `git merge-tree` ne prévoit aucun conflit avec la
branche monitoring. La PR n'avait aucune revue enregistrée dans GitHub.
L'équipe a ensuite explicitement autorisé son intégration dans la branche de
consolidation. La fusion locale sans conflit est en cours de validation avant
publication.

Le run CI #9, ID `50697977385`, correspond exactement à `5bc423d` et a réussi :

- Quality, Tests, SonarQube, JMeter, MLflow, Production smoke et package Azure
  sont verts ; le déploiement Azure est `skipped` ;
- Linux Python 3.11.18 : 174 tests réussis, 3 ignorés, couverture 82 % ;
- Quality Gate SonarCloud : `PASSED`, zéro nouvelle issue, zéro hotspot ;
- JMeter : 200 requêtes, zéro erreur, P95 5 ms ;
- MLflow : NDCG@5 test 0,656, seuil 0,60 atteint ;
- cinq artefacts existent : `test-reports`, `performance-reports`,
  `model-selection`, `production-smoke-logs` et
  `azure-deployment-package`.

Ce run valide la branche SonarCloud basée sur `35c42ff`, pas encore la branche
consolidée avec monitoring. Un nouveau run complet reste obligatoire après
intégration.

### Azure App Service et OIDC

L'abonnement `Azure for Students` est actif. Le Resource Group
`rg-ematching-anapec-dev` existe ; le plan Linux
`asp-ematching-anapec-dev` est F1 Free en Denmark East et la Web App
`ematching-anapec-api-dev` est Running sous Python 3.11, HTTPS uniquement,
avec un worker. La commande enregistrée est `bash deployment/startup.sh` et
correspond au chemin réel dans le ZIP.

Les paramètres légers sont `EMATCHING_MODEL=none`, `WEB_CONCURRENCY=1` et
`UVICORN_LOG_LEVEL=info`. `SCM_DO_BUILD_DURING_DEPLOYMENT=true` a été ajouté
pour que le ZIP Deploy exécute Oryx et installe `requirements.txt` puis le
wheel. `ENABLE_ORYX_BUILD` et `WEBSITE_RUN_FROM_PACKAGE` restent absents afin
d'éviter une stratégie incompatible.

L'identité managée `id-ematching-anapec-github-dev` a été créée en Denmark
East. Sa fédération `github-main` accepte uniquement
`repo:trombatimalak/E-MATCHING-ANAPEC:ref:refs/heads/main`, avec l'audience
`api://AzureADTokenExchange`. Elle possède le rôle `Website Contributor`
uniquement sur la Web App. Aucun secret client n'a été créé. Les trois secrets
GitHub Azure sont enregistrés sans exposer leurs valeurs. Les variables
`AZURE_WEBAPP_NAME`, `AZURE_WEBAPP_URL` et `AZURE_DEPLOY_ENABLED=false` sont
configurées. Le secret `SONAR_TOKEN` et la variable `SONAR_HOST_URL` sont
également présents.

Avant tout déploiement, `/`, `/health`, `/ready` et `/docs` ont réellement
répondu HTTP 503. Le statut Azure Running n'est donc pas présenté comme une API
fonctionnelle.

### Smoke test étendu

`deployment/smoke_tests.py` contrôle désormais `/health`, `/ready`, `/docs`,
`/openapi.json`, `/api/v1/models/info`, la prédiction synthétique et
`/metrics`. Il vérifie le document OpenAPI, la disponibilité du moteur, les
recommandations et scores, les séries Prometheus requises et l'absence de
l'identifiant synthétique dans les métriques. Le scénario local positif a
réussi sur les sept endpoints ; après arrêt de l'API, le scénario négatif a
retourné le code 1 attendu.

Le mode Azure `none` est un mode de démonstration léger sans Qwen3 ni PyTorch ;
il ne constitue pas le choix définitif du modèle. Prometheus et Grafana ne sont
pas déployés sur Azure : seul l'endpoint `/metrics` appartient au backend.

Après ces changements, la suite complète sous Python 3.11.13 dans
`.venv-mlops` a donné **180 tests réussis, 2 ignorés, 1 avertissement** et
**82 %** de couverture. `pip check`, Ruff et Black (65 fichiers) ont réussi.
Un second run dans l'environnement de développement Python 3.12 sans MLflow a
donné 179 réussis et 3 ignorés ; l'écart correspond au test MLflow explicitement
ignoré dans cet environnement, pas à un échec applicatif.

`RAPPORT_FINAL_SAFIA.tex` a été recompilé hors du dépôt avec LaTeXmk 4.88 :
compilation réussie, 13 pages, 421 179 octets, sans débordement ni référence
indéfinie signalés dans le journal.
