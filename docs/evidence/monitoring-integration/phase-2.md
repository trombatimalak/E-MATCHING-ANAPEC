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
