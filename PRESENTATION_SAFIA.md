# Présentation — Contribution DevOps et monitoring

Support de 8 diapositives. Les chiffres ci-dessous proviennent des validations
locales ou des runs antérieurs explicitement identifiés. Ne pas présenter les
résultats locaux comme un statut GitHub Actions ou Azure.

## Diapositive 1 — Contexte et objectif

**À afficher**

- E-Matching ANAPEC : API FastAPI de recommandation d'offres.
- Objectif de ma contribution : rendre l'intégration reproductible,
  observable et préparée à une livraison contrôlée.
- Branche dédiée : `integration/cicd-quality-mlops-monitoring`.

**Illustration recommandée**

- Schéma simple : API → moteur `Recommender` → Prometheus → Grafana.
- N'utiliser que la topologie présente dans le dépôt ; éviter des icônes ou
  ressources Azure qui laisseraient croire à un déploiement.

**Explication orale**

« Mon périmètre porte sur l'industrialisation : dépendances verrouillées,
contrôles de qualité, packaging et supervision. La Web App F1 existe désormais
en Denmark East ; le déploiement reste désactivé jusqu'à la validation du
commit consolidé et à l'activation explicite depuis main. »

## Diapositive 2 — Dépendance manquante : diagnostic et correction

**À afficher**

- Cause observée au démarrage : `ModuleNotFoundError: psutil`.
- `metrics.py` importe `psutil` et `prometheus_client` au chargement.
- Versions ajoutées aux dépendances de production et aux trois verrous :
  `psutil 7.2.2`, `prometheus-client 0.27.0`.
- Psycopg conservé à `3.3.10` avec l'implémentation `binary`.

**Illustration recommandée**

- Extrait de la table des dépendances dans `pyproject.toml`, avant/après si
  cette capture historique est disponible ; sinon afficher les trois versions
  verrouillées, sans fabriquer de capture.

**Explication orale**

« L'erreur venait d'une dépendance runtime absente des manifestes, pas d'un
problème Prometheus. La correction est dans la source des dépendances puis
propagée dans les fichiers verrouillés. Je n'ai pas modifié les versions
Psycopg ni contourné Smart App Control sous Windows. »

## Diapositive 3 — Chaîne CI/CD et garde-fous

**À afficher**

- Quality : `pip check`, Ruff, Black.
- Tests : Pytest et rapports de couverture.
- Contrôles en aval : smoke production, SonarQube, JMeter, MLflow.
- Packaging/déploiement conditionnés par les contrôles requis.
- Déploiement autorisé uniquement sur un push `main` avec
  `AZURE_DEPLOY_ENABLED=true` ; aucun contrôle désactivé.

**Illustration recommandée**

- Diagramme du workflow dans `docs/ci.md`, en mettant en évidence les
  dépendances entre jobs et la barrière SonarQube.

**Explication orale**

« Le pipeline est conçu pour échouer explicitement si une barrière requise
échoue ou manque. Les résultats locaux que je présente ne se substituent pas
aux exécutions GitHub Actions. »

## Diapositive 4 — Validation locale de la version intégrée

**À afficher**

- **180 tests réussis**, **2 ignorés**, **1 avertissement**.
- Couverture mesurée : **82 %**.
- `pip check` : aucune dépendance cassée.
- Ruff : réussi ; Black : **65 fichiers inchangés**.
- Environnement local propre sous Python 3.11.13.

**Illustration recommandée**

- Capture ou extrait vérifiable du journal
  `docs/evidence/monitoring-integration/quality-and-tests.log`.

**Explication orale**

« Ces mesures sont celles du run local complet sur la version intégrée.
Elles ne représentent pas une exécution CI distante. Le run local monitoring
a ignoré deux tests ; le run CI SonarCloud, sur un périmètre antérieur, en a
ignoré trois. Les deux preuves sont distinguées. »

## Diapositive 5 — Monitoring : preuve Prometheus et Grafana

**À afficher**

- Datasource Grafana : `OK`.
- Dashboard provisionné : **9 panneaux**.
- Cible `ematching-api` : **UP** (`min(up)=1`).
- Capture Grafana de phase 2 : `min(up)=1`, compteur **4**, dashboard à 9 panneaux.
- Après JMeter, Prometheus a retourné `min(up)=1` et un compteur de **204**.
- Capture réelle : `docs/evidence/monitoring-integration/screenshots/grafana-dashboard.png`.

**Illustration recommandée**

- Utiliser la capture réelle ci-dessus ; elle précède le scénario JMeter et
  affiche alors le compteur 4.
- Le contrôle final Prometheus direct a retourné 204 après JMeter. La nouvelle
  consultation de l'API Grafana sans authentification a reçu HTTP 401 ; ne pas
  présenter 204 comme une valeur relue dans Grafana.
- Le panneau d'erreur « No data » indique qu'aucun 5xx n'a été généré pendant
  le scénario de capture, pas une disponibilité de production.

**Explication orale**

« Prometheus résout l'API via `host.docker.internal` dans l'environnement
Docker testé. Grafana interroge réellement la datasource et rend le dashboard.
Les requêtes sont synthétiques et les métriques n'exposent pas de données
personnelles comme labels. »

## Diapositive 6 — Package Azure validé localement

**À afficher**

- ZIP reconstruit : **129 902 octets**, contenu contrôlé.
- Installation isolée sous Python 3.11.13 ; `pip check` réussi.
- Ressources runtime : **7/7** présentes.
- Smoke tests : `/health`, `/ready`, `/docs`, `/openapi.json`, informations du
  modèle, prédiction (3 recommandations) et `/metrics` réussis.
- SHA-256 :
  `112599461998d231f7e70edf0b9dc3663808c132f2aa3b5af90774a93a412b4d`.

**Illustration recommandée**

- Afficher `azure-package-manifest.txt` et
  `azure-package-sha256-verification.txt`, ou une capture du terminal réelle.

**Explication orale**

« J'ai construit puis installé le ZIP hors du dépôt, et revérifié son empreinte.
Le démarrage et les endpoints ont été testés localement. Cela valide le
package, mais ne constitue pas un déploiement ni une validation Azure. »

## Diapositive 7 — Résultats CI et Azure

**À afficher**

- PR #13 : commit `5bc423d`, run CI #9 réellement réussi.
- Run : https://github.com/trombatimalak/E-MATCHING-ANAPEC/actions/runs/50697977385
- Quality, tests, SonarCloud, JMeter, MLflow, smoke production et package
  Azure : verts ; déploiement : `skipped`.
- SonarCloud : Quality Gate `PASSED`, zéro nouvelle issue, zéro hotspot.
- CI Linux : 174 tests réussis, 3 ignorés, couverture 82 % ; JMeter P95 5 ms,
  0 erreur ; NDCG@5 test 0,656.
- Web App Linux Python 3.11 sur F1 Free en Denmark East : créée et Running.
- OIDC Azure : identité fédérée créée, rôle `Website Contributor` limité à la
  Web App ; secrets et variables GitHub configurés sans exposer leurs valeurs.
- Avant déploiement, `/health`, `/ready` et `/docs` retournent HTTP 503.

**Illustration recommandée**

- Capture réelle du run GitHub antérieur si disponible ; distinguer visuellement
  ce run du commit actuel.
- À défaut, utiliser un tableau à deux colonnes « local » / « GitHub Actions »,
  sans simuler l'interface GitHub.

**Explication orale**

« Le run #9 prouve le fonctionnement distant des barrières sur la branche
SonarCloud. Il ne valide pas encore le commit final incluant monitoring. La Web
App existe, mais HTTP 503 confirme qu'une ressource Running n'est pas encore
une API déployée. »

## Diapositive 8 — Conclusion et prochaines étapes

**À afficher**

- Correctifs et preuves publiés sur la branche d'intégration dédiée.
- Pas de modification directe de `main`, pas de force push, pas encore de
  déploiement Azure.
- Les changements de la PR #13 sont intégrés dans la consolidation locale.
- Lancer le pipeline final, obtenir l'autorisation de fusion vers `main`, puis
  déployer sans contourner les gates.

**Illustration recommandée**

- Frise « validation locale → run SonarCloud #9 → consolidation → pipeline
  final → Azure après autorisation ».
- Utiliser uniquement des statuts réels ; ne pas colorer une étape distante
  comme réussie.

**Explication orale**

« La contribution livre une base reproductible, une observabilité locale et
une Quality Gate distante réelle. L'infrastructure F1 et l'OIDC Azure existent.
La contribution ne sera entièrement terminée qu'après validation du commit
consolidé, fusion autorisée vers main et smoke tests Azure réels. »
