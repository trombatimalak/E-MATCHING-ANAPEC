# Preuves — intégration monitoring, phase 2

Date des contrôles : 20 décembre 2026. Branche intégrée :
`integration/cicd-quality-mlops-monitoring`. Les fichiers présentés ici sont
des sorties réelles. Tous les profils envoyés à l'API pour les smoke tests et
les requêtes Grafana sont synthétiques.

## Grafana et Prometheus

Stack réutilisée depuis la phase 1 ; aucun conteneur d'un autre projet n'a été
arrêté.

| Contrôle | Résultat observé |
|---|---|
| Santé Grafana | `database: ok`, Grafana 12.4.2 |
| Santé datasource `/api/datasources/uid/prometheus/health` | `status: OK`, requête Prometheus réussie |
| Dashboard `/api/dashboards/uid/ematching-prod` | Dashboard provisionné, 9 panneaux |
| Cible Prometheus `ematching-api` | `health: up`, `http://host.docker.internal:8000/metrics` |
| Requête Grafana `min(up{job="ematching-api"})` | `1` |
| Requête Grafana `sum(ematching_matchings_total)` | `4` |
| Appels synthétiques POST `/api/v1/matching/predict` | 3 appels HTTP 200, 2 recommandations par appel |
| Capture du rendu | `screenshots/grafana-dashboard.png` |

Le compteur final à 4 comprend le smoke test déjà réalisé en phase 1 et les
trois requêtes synthétiques de cette phase. La capture montre également le
score moyen du Top 1 à 0.288 pour les données observées. Le panneau de taux
d'erreur indique « No data » : aucun 5xx n'a été généré pendant ce scénario.
Cela ne constitue ni une erreur de requête ni une mesure de taux d'erreur nul.

Fichiers de preuve :

- `grafana-health.json` — santé du serveur Grafana ;
- `grafana-datasource-health.json` — réponse réelle de la datasource ;
- `grafana-dashboard.json` — dashboard renvoyé par l'API Grafana ;
- `grafana-query-api-up.json` et `grafana-query-matchings.json` — réponses
  PromQL exécutées via Grafana ;
- `prometheus-target-phase-2.json` — cible observée via l'API Prometheus ;
- `grafana-synthetic-requests.txt` et `grafana-controls.txt` — synthèse des
  requêtes et valeurs contrôlées ;
- `screenshots/grafana-dashboard.png` — capture d'écran réelle du dashboard.

## Portabilité Docker et confidentialité

Le mapping `host.docker.internal:host-gateway` a permis au conteneur Prometheus
de résoudre l'API dans l'environnement Docker Engine utilisé. Ce résultat ne
garantit pas le même comportement sous toutes les versions de Docker Desktop,
les environnements Linux natifs ou les réseaux d'entreprise. Le premier
montage de configuration depuis `Desktop` a été refusé par Docker Desktop
(`operation not permitted`) ; la validation a réutilisé les fichiers sous
`/tmp/ematching-monitoring-validation/`. Les interfaces Grafana et Prometheus
restaient publiées sur `127.0.0.1`.

Les requêtes sont fictives. Les labels observés restent techniques et bornés ;
aucun nom, identifiant candidat, texte de CV ou donnée personnelle n'est
présenté comme label de métrique. Smart App Control n'a pas été désactivé ni
contourné.

## Suite locale sur la version intégrée

Exécutée dans un environnement Python 3.11 propre, sans relancer ces contrôles
après leur réussite :

```text
pip check: No broken requirements found.
Ruff: All checks passed.
Black: 65 files would be left unchanged.
Pytest: 179 passed, 3 skipped, 1 warning.
Coverage total: 82%.
```

Le journal complet est conservé dans `quality-and-tests.log`. Il s'agit de
validations locales ; aucune conclusion n'est tirée sur l'exécution Linux
distante ou GitHub Actions à partir de ces résultats.

La sélection MLflow locale sans embeddings, exécutée sur cette branche avant
la demande d'interrompre les validations secondaires, a retenu « règles a
priori alpha=0.3 » : NDCG@5 validation 0.746, NDCG@5 test 0.656, seuil test
0.60 atteint. Sa sortie complète est `mlflow-selection.log`. JMeter n'a pas
été relancé pour cette phase.

## Package Azure — construction et vérification locale

Commande de construction exécutée depuis la racine du dépôt :

```bash
PYTHON_BIN=.venv-mlops/bin/python \
  deployment/build_azure_package.sh /tmp/ematching-monitoring-final-package/ematching-azure.zip
```

Le ZIP local fait 129 896 octets et contient le wheel,
`requirements.txt` et `deployment/startup.sh`. `unzip -t` a rapporté
`No errors detected in compressed data`. Empreinte :

```text
b26e0c887b1692035e3a9dac622e55d9d7e790a8343221e5ea2a4805fc0b03d7  ematching-azure.zip
```

La vérification `shasum -a 256 -c` a retourné `ematching-azure.zip: OK`.
L'archive a ensuite été extraite et installée dans un environnement virtuel
Python 3.11.13 isolé. `pip check` n'a signalé aucun conflit ; 7/7 ressources
runtime étaient présentes sous le préfixe installé. Versions constatées :
`psutil 7.2.2`, `prometheus-client 0.27.0`, Psycopg `3.3.10 (binary)`.

Smoke tests depuis le package installé :

```text
PASS GET /health
PASS GET /ready
PASS GET /docs
PASS POST /api/v1/matching/predict (3 recommandations)
PASS GET /metrics (exposition Prometheus présente)
```

Le service de test a écouté localement sur le port 18119 et a été arrêté après
les contrôles. Aucun déploiement ni appel à une ressource Azure n'a été fait.

Un premier `pip install -r` a été exécuté depuis la racine du dépôt. Comme le
verrou du ZIP référence le wheel par chemin relatif, pip a alors cherché ce
wheel à la mauvaise racine et a échoué. L'installation depuis le répertoire
extrait du ZIP a réussi. Le premier échec est conservé dans
`azure-package-first-install-error.txt` et ne correspond pas à un échec du
package construit.

Preuves du package :

- `azure-package-build.txt` et `azure-package-manifest.txt` ;
- `azure-package-file.txt` pour la taille mesurée ;
- `azure-package-archive-check.txt` ;
- `azure-package-sha256.txt` et `azure-package-sha256-verification.txt` ;
- `azure-package-pip-check.txt` et `azure-package-installed-resources.txt` ;
- `azure-package-smoke.txt`.

## GitHub Actions, Azure et limites restantes

Les validations ci-dessus sont locales. Le dernier run GitHub Actions
documenté, sur le commit antérieur `c362a28`, a validé `quality`, `tests`,
`production-smoke`, JMeter et MLflow. Son job SonarQube a échoué avant analyse,
car `SONAR_HOST_URL` et `SONAR_TOKEN` n'étaient pas renseignés. La Quality Gate
n'a donc pas rendu de verdict ; les jobs packaging/déploiement en aval ont été
ignorés. Aucun run Actions n'est revendiqué pour le commit intégré `f10872a`.

Le quota App Service F1 institutionnel documenté est nul dans les régions
examinées. Le package a été vérifié localement mais n'a pas été publié comme
artefact GitHub et aucune instance Azure n'a été créée. `AZURE_DEPLOY_ENABLED`
reste `false`. Les valeurs SonarQube et l'augmentation/attribution de quota
restent des dépendances externes.

Le rapport `RAPPORT_FINAL_SAFIA.tex` a été compilé localement avec `latexmk`
en mode `-halt-on-error` ; la compilation a réussi. Le PDF généré est resté
dans le répertoire temporaire de validation. L'image du dashboard est une
capture réelle incluse séparément sous `screenshots/`.

## Revalidation finale sur le code intégré

Date : 20 décembre 2026 UTC. L'arbre applicatif testé correspond au commit
`a551520` de `integration/cicd-quality-mlops-monitoring`; les changements
postérieurs dans cette passe ne modifient que documentation et preuves.

### Contrôles locaux

| Contrôle | Résultat observé |
|---|---|
| Python | 3.11.13 |
| `pip check` | `No broken requirements found.` |
| Ruff | `All checks passed!` |
| Black | 65 fichiers inchangés |
| Pytest complet | 180 réussis, 2 ignorés, 1 avertissement |
| Couverture | 82 % (1778 statements, 313 missed) |
| MLflow sans embeddings | règles a priori `alpha=0.3`; NDCG@5 validation 0.746, test 0.656, seuil 0.60 atteint |
| JMeter 5.6.3 / Java 17 local | 200 requêtes, 0 erreur, moyenne 127.57 ms, P95 221 ms ; seuil P95 500 ms et taux d'erreur 1 % respectés |

L'avertissement Pytest est une dépréciation Starlette TestClient/httpx. Les
résultats bruts de qualité et MLflow sont dans `final-local-quality.txt` et
`final-mlflow.txt`. JMeter a aussi conservé son journal et ses 200 échantillons
dans `final-jmeter-output.txt` et `final-jmeter-results.jtl`. Ces résultats
sont locaux ; les deux runs Actions de référence utilisaient Java 21.

### Revalidation du package Azure, sans déploiement

Le package a été reconstruit à partir de la branche et mesure 129 902 octets.
`unzip -t` a réussi et le contrôle SHA-256 a retourné `OK` :

```text
112599461998d231f7e70edf0b9dc3663808c132f2aa3b5af90774a93a412b4d
```

Le ZIP a été extrait puis installé dans un venv isolé Python 3.11.13.
`pip check` a réussi, les ressources runtime attendues étaient présentes
(7/7), et les versions trouvées étaient `psutil 7.2.2`,
`prometheus-client 0.27.0`, `psycopg 3.3.10 (binary)`. Les dépendances lourdes
`torch`, `transformers`, `sentence_transformers` et Streamlit étaient absentes.
Les smoke tests du package ont validé `/health`, `/ready`, `/docs` et une
prédiction synthétique avec 3 recommandations. `/metrics` a été analysé avec le
parseur Prometheus : 14 familles valides, dont la famille de matching. Le
serveur temporaire a utilisé `127.0.0.1:18473` et a été arrêté après le test.

Les preuves sont `final-azure-build.txt`, `final-azure-manifest.txt`,
`final-azure-archive-check.txt`, `final-azure-sha256.txt`,
`final-azure-sha256-check.txt`, `final-azure-pip-check.txt`,
`final-azure-installed-resources.txt`, `final-azure-smoke.txt`,
`final-azure-package-metrics.txt` et `final-azure-metrics-validation.txt`.
Le ZIP n'a pas été déployé ; aucune ressource Azure n'a été créée et
`AZURE_DEPLOY_ENABLED=false` reste inchangé.

### Monitoring après JMeter

Le service API et la stack Docker de monitoring déjà actifs ont été réutilisés ;
aucun conteneur n'a été arrêté. La vérification finale a retourné
`GET /health = {"status":"ok"}`, la cible Prometheus `ematching-api` à l'état
`up` (`http://host.docker.internal:8000/metrics`),
`min(up{job="ematching-api"}) = 1` et
`sum(ematching_matchings_total) = 204` après le scénario JMeter. Les réponses
brutes sont dans `final-monitoring-api-health.json`,
`final-monitoring-api-metrics.txt`, `final-prometheus-targets.json`,
`final-prometheus-up-query.json` et
`final-prometheus-matchings-query.json`.

La preuve réelle Grafana antérieure de cette phase reste valable :
`grafana-datasource-health.json` indiquait `OK`, le dashboard
`ematching-prod` avait neuf panneaux et les requêtes exécutées via Grafana
avaient retourné `up=1` et `matchings=4`; la capture correspond à ces valeurs
avant le scénario JMeter. En revanche, la revalidation finale sans
authentification de l'API Grafana a répondu HTTP 401. Aucune authentification
n'a été recherchée, consultée ou modifiée. La valeur 204 est une lecture
directe Prometheus et ne doit pas être présentée comme une nouvelle requête
Grafana.

### GitHub Actions et consolidation

Le code applicatif revalidé était à `a551520`. Aucun run Actions n'existe pour
la branche dédiée ; les commits publiés ensuite ne changent que la
documentation et les preuves. Les runs #5 et
#6 disponibles portaient sur l'ancien head `35c42ff` de
`integration/cicd-quality-mlops`. Ils ont réussi pour Quality, Tests,
Production smoke, JMeter et MLflow ; SonarQube a échoué à la validation de
configuration, l'analyse/Quality Gate a été ignorée et la préparation du
déploiement a été ignorée. Le workflow déclare `workflow_dispatch`, mais
l'interface GitHub disponible ici ne proposait que des opérations de lecture ;
aucun nouveau run n'a été déclenché. Détails :

- https://github.com/trombatimalak/E-MATCHING-ANAPEC/actions/runs/50678945591
- https://github.com/trombatimalak/E-MATCHING-ANAPEC/actions/runs/50679111683

Les variables externes `SONAR_HOST_URL` et `SONAR_TOKEN` manquaient dans ces
runs ; aucune Quality Gate n'est donc revendiquée pour la version intégrée.
La PR #13 d'Imane, `feature/sonarcloud-ci` (`ff7e9a5`) vers
`integration/cicd-quality-mlops`, est ouverte et non fusionnée. Elle modifie
`sonar-project.properties` et `.github/workflows/ci.yml`. Le nouveau workflow
est mal formé : son premier commit d'intégration CI (`60b7e9c`) imbriquait
`pull_request` sous `push`. Le dernier commit (`ff7e9a5`) déplace `branches` hors de
`pull_request` : l'analyse PyYAML retourne `pull_request: null` et un événement
`branches` au niveau supérieur, qui n'est pas un déclencheur valide. Les runs
Actions #7 et #8 se sont terminés en échec avec zéro job ; aucun check n'est
enregistré pour la PR. Preuves : `final-pr13-workflow-audit.txt`,
https://github.com/trombatimalak/E-MATCHING-ANAPEC/actions/runs/50697164608 et
https://github.com/trombatimalak/E-MATCHING-ANAPEC/actions/runs/50697393050.
La PR ajoute aussi `sonar.projectKey` et `sonar.organization`, mais ne fournit
pas `SONAR_HOST_URL` (variable du dépôt) ni `SONAR_TOKEN` (secret). Elle n'est
pas incluse dans le commit testé ou dans la branche dédiée.
La PR #11 pointe toujours de `integration/cicd-quality-mlops` à `main`, et la
PR #12 pointe de `feature/monitoring` à `main`. La voie prudente est une PR de
`integration/cicd-quality-mlops-monitoring` vers
`integration/cicd-quality-mlops`, revue avant mise à jour de la tête de la
PR #11. Cette étape intermédiaire n'a pas été créée ici, les outils GitHub
disponibles ne fournissant pas l'action de création de PR. Les branches
`feature/db-schema` et `feature/frontend-react-vite` et leurs PR restent
distinctes ; aucun changement n'a été fait sur `main` ou `feature/monitoring`.
Pour ne pas perdre les changements de la PR #13, corriger le schéma d'indentation
et valider les jobs réels avant intégration à la branche qualité ; ouvrir
ensuite la PR intermédiaire de monitoring contre cette base mise à jour.

Le quota App Service F1 institutionnel documenté à zéro bloque toujours la
création de l'instance Azure. Aucun déploiement distant n'a été tenté. Les
preuves de cette revalidation sont également synthétisées dans
`final-monitoring-verification.txt`. Le rapport LaTeX actualisé a été
recompilé avec `latexmk -pdf -interaction=nonstopmode -halt-on-error` ; le PDF
fait 13 pages. Le journal est `final-latex-validation.txt`.
