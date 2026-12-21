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
contrôles de qualité, packaging et supervision. Le déploiement distant reste
désactivé tant que les blocages de quota et de configuration externe ne sont
pas levés. »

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
- `AZURE_DEPLOY_ENABLED=false`; aucun contrôle désactivé.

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
Elles ne représentent pas une exécution CI distante. Trois tests ont été
ignorés et un avertissement est signalé, sans masquer les échecs. »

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
- Smoke tests : `/health`, `/ready`, `/docs`, prédiction (3 recommandations),
  `/metrics` réussis.
- SHA-256 :
  `112599461998d231f7e70edf0b9dc3663808c132f2aa3b5af90774a93a412b4d`.

**Illustration recommandée**

- Afficher `azure-package-manifest.txt` et
  `azure-package-sha256-verification.txt`, ou une capture du terminal réelle.

**Explication orale**

« J'ai construit puis installé le ZIP hors du dépôt, et revérifié son empreinte.
Le démarrage et les endpoints ont été testés localement. Cela valide le
package, mais ne constitue pas un déploiement ni une validation Azure. »

## Diapositive 7 — Résultats CI et blocages externes

**À afficher**

- Runs Actions #5 et #6 : commit antérieur `35c42ff` sur
  `integration/cicd-quality-mlops`.
- Quality, tests, smoke production, JMeter et MLflow ont réussi sur ces runs.
- SonarQube non exécuté : `SONAR_HOST_URL` et `SONAR_TOKEN` absents.
- PR #13 (head `ff7e9a5`) propose la config SonarCloud, mais le dernier YAML
  place `branches` au mauvais niveau : les runs #7 et #8 échouent sans job.
- Run #7 : https://github.com/trombatimalak/E-MATCHING-ANAPEC/actions/runs/50697164608
- Run #8 : https://github.com/trombatimalak/E-MATCHING-ANAPEC/actions/runs/50697393050
- Corriger et valider la PR #13 avant intégration ; les valeurs Sonar externes
  restent nécessaires.
- Quota App Service F1 institutionnel documenté à **zéro**.
- Aucun run Actions disponible pour `integration/cicd-quality-mlops-monitoring`
  ni pour son commit `a551520`.
- Le dispatch manuel est requis ; aucun outil d'écriture GitHub n'était
  disponible dans cette session.

**Illustration recommandée**

- Capture réelle du run GitHub antérieur si disponible ; distinguer visuellement
  ce run du commit actuel.
- À défaut, utiliser un tableau à deux colonnes « local » / « GitHub Actions »,
  sans simuler l'interface GitHub.

**Explication orale**

« Les contrôles locaux ont réussi. Les runs distants disponibles concernent un
commit précédent ; ils ont bloqué à la configuration Sonar avant analyse, donc
la Quality Gate n'a pas rendu de verdict sur la branche intégrée. Le quota
empêche de créer l'App Service. »

## Diapositive 8 — Conclusion et prochaines étapes

**À afficher**

- Correctifs et preuves publiés sur la branche d'intégration dédiée.
- Pas de modification de `main`, pas de force push, pas de déploiement Azure.
- Priorités externes : configurer SonarQube et résoudre le quota Azure.
- Configurer SonarQube et lancer le workflow sur la branche dédiée ; faire
  examiner la PR vers la branche d'intégration et faire valider Windows par
  l'équipe IT.

**Illustration recommandée**

- Frise « réalisé localement → validation CI à obtenir → Azure après quota et
  autorisation ».
- Utiliser uniquement des statuts réels ; ne pas colorer une étape distante
  comme réussie.

**Explication orale**

« La contribution livre une base vérifiée et reproductible avec une observabilité
réelle en local. Les limites sont explicites : pas de Quality Gate actuelle
pour ce commit, pas de ressource Azure et pas de résultat Windows. La suite
dépend de la configuration et des autorisations externes, pas d'un
contournement technique. »
