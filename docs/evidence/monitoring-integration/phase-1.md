# Preuves — intégration monitoring, phase 1

Date des contrôles : 20 décembre 2026 (UTC).

## Git et fusion

- `git fetch --prune origin` a réussi.
- Référence d'intégration avant fusion : `35c42ff`.
- Branche distante monitoring : `origin/feature/monitoring` à `f8b9ab5`.
- Ancêtre commun : `d011339`.
- Nouvelle branche locale : `integration/cicd-quality-mlops-monitoring`.
- Fusion normale sans conflit : commit `2ac3c52`.
- Ni `main` ni `feature/monitoring` n'ont été modifiées.

## Cause confirmée et dépendances

Avant correction, les tests de monitoring échouaient à la collecte avec :

```text
ModuleNotFoundError: No module named 'psutil'
```

`src/ematching/api/metrics.py` importe `psutil` et `prometheus_client` au
chargement ; `src/ematching/api/app.py` importe ce module au démarrage. Aucun
des deux paquets n'était déclaré dans `pyproject.toml` ni dans les verrous de
production, développement ou MLOps. L'installation de production ne pouvait
donc pas satisfaire ces imports. Les versions ajoutées sont
`prometheus-client==0.27.0` et `psutil==7.2.2`, déclarées comme dépendances
principales puis verrouillées avec pip-tools 7.5.2 sous Python 3.11.16.

Psycopg est resté inchangé : `psycopg[binary]==3.3.10` et
`psycopg-binary==3.3.10`. La documentation Psycopg décrit la variante binaire
comme autonome (pas de `libpq` système ni de compilateur), la variante `c`
comme liée aux bibliothèques et outils système, et la variante pure Python
comme dépendante de `libpq` système et moins performante. PyPI publie pour la
version verrouillée des roues Python 3.11 Windows x64 et Linux manylinux x86_64.
Le conteneur Linux a effectivement chargé l'implémentation `binary`.

Le blocage Smart App Control est un signalement Windows fourni par l'équipe,
cohérent avec le chargement de la DLL libpq de la variante binaire ; il n'a pas
été reproduit sur macOS. Aucune protection Windows n'a été désactivée ni
contournée. La compatibilité Windows reste à valider par l'équipe IT dans un
environnement autorisé.

## Contrôles locaux et tests ciblés

Environnement de développement local Python 3.12.10, après installation des
verrous mis à jour :

```text
pip check: No broken requirements found.
pytest -q tests/test_metrics.py tests/test_api.py: 30 passed, 1 warning
Ruff (3 fichiers): All checks passed!
Black (3 fichiers): 3 files would be left unchanged.
```

Le test initial `test_http_metrics_are_collected` attendait un label
`/docs`, mais le chemin Swagger spécial est correctement classé
`unmatched`. Après observation des échantillons, le test cible `/health`, qui
est un gabarit d'API stable. Le test de confidentialité a aussi vérifié le
refus d'un nom et d'une adresse e-mail comme labels.

## Conteneurs et réseau

Les ports 8000, 9090 et 3000 étaient libres avant démarrage. Les autres
conteneurs Docker actifs ont été inspectés ; aucun n'a été arrêté ni modifié.
Le premier `docker compose up` depuis `Desktop` a échoué au montage du fichier
Prometheus (`operation not permitted`). La copie temporaire des seuls fichiers
de configuration sous `/tmp/ematching-monitoring-validation/` a permis au
même Compose, isolé par le projet `ematching-monitoring-validation`, de
démarrer.

Le conteneur API a utilisé Python 3.11.16 sur Linux, le code fusionné et les
dépendances déclarées dans `pyproject.toml`. Les versions constatées dans le
conteneur étaient :

```text
psutil 7.2.2
prometheus-client 0.27.0
psycopg 3.3.10 (implémentation binary)
pip check: No broken requirements found.
```

Le script `deployment/smoke_tests.py` a réussi avec des données synthétiques :

```text
PASS GET /health
PASS GET /ready
PASS GET /docs
PASS POST /api/v1/matching/predict (3 recommandations)
Tous les smoke tests ont réussi.
```

`GET /metrics` a retourné 200 et des échantillons Prometheus valides. Après le
smoke test, le compteur `ematching_matchings_total{engine="rule-semantic-v2"}`
valait `1.0`. Prometheus a découvert
`http://host.docker.internal:8000/metrics` avec `health: up` ; la requête
PromQL sur ce compteur a retourné la valeur `1`.

Preuves machine supplémentaires :

- [`metrics-after-smoke.txt`](./metrics-after-smoke.txt) — réponse réellement
  recueillie sur `GET /metrics` après les requêtes synthétiques ;
- [`prometheus-target.json`](./prometheus-target.json) — état du scrape lu via
  l'API Prometheus ;
- [`prometheus-matching-query.json`](./prometheus-matching-query.json) —
  réponse réelle de la requête PromQL sur le compteur de matching.
- [`grafana-health.json`](./grafana-health.json) — réponse réelle de
  disponibilité Grafana (ce fichier ne prouve pas encore une requête datasource).
- [`compose-status.txt`](./compose-status.txt) — état des deux services de
  supervision pendant la validation.

Grafana a répondu à `GET /api/health` avec `database: ok`. La réception de
métriques dans Grafana et le rendu du dashboard sont reportés à la phase 2 ;
ils ne sont pas déclarés validés ici. Aucun screenshot n'a été capturé.
Emplacement réservé si des captures sont produites en phase 2 :
`docs/evidence/monitoring-integration/screenshots/`.

## Périmètre reporté

À la demande de l'équipe, les validations complètes JMeter, MLflow, Grafana,
package Azure/SHA-256, GitHub Actions et le rapport LaTeX sont reportées à la
phase 2. Aucun package Azure n'a été construit, aucune ressource Azure créée
et aucun déploiement exécuté.
