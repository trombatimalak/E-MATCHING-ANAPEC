# Supervision Prometheus et Grafana

L'API FastAPI expose `GET /metrics` avec `prometheus-client`. Le middleware
mesure les requêtes HTTP et leur durée en utilisant le gabarit de route, la
méthode et le code HTTP. Les métriques métier agrègent le moteur de matching,
le meilleur score et les résultats d'analyse CV. `psutil` fournit la mémoire
résidente du processus.

Les labels sont bornés : les routes inconnues deviennent `unmatched`, les
noms de moteur sont validés par un motif fixe et les résultats CV sont limités
à `ok`, `refused` ou `error`. Aucun identifiant, nom, texte de CV ou valeur
d'entrée n'est utilisé comme label. Les tests de monitoring vérifient
explicitement le refus de noms et d'adresses e-mail comme labels.

## Topologie locale

`monitoring/docker-compose.yml` démarre uniquement Prometheus et Grafana.
L'API est un service séparé et doit écouter sur `0.0.0.0:8000`, avec le port
8000 publié sur l'hôte. Prometheus utilise `host.docker.internal:8000`; le
mapping `host-gateway` dans Compose permet la résolution vers l'hôte sous
Docker Engine Linux. Les interfaces Prometheus et Grafana sont liées à
`127.0.0.1` et ne sont donc pas exposées sur toutes les interfaces.

Depuis la racine du dépôt :

```bash
docker compose -p ematching-monitoring -f monitoring/docker-compose.yml up -d
EMATCHING_MODEL=none PORT=8000 deployment/startup.sh
```

Le backend en mode `none` n'utilise ni Qwen ni PyTorch. Pour arrêter cette
stack locale, utiliser le même nom de projet Compose ; ne pas arrêter des
conteneurs appartenant à d'autres projets.

Grafana provisionne la source Prometheus et le tableau de bord depuis
`monitoring/grafana/provisioning/` et `monitoring/grafana/dashboards/`.
Le mot de passe admin de développement par défaut (`admin`) ne doit pas être
exposé à un réseau : fournir `GRAFANA_ADMIN_PASSWORD` avant toute utilisation
autre que locale.

## Configuration Azure

`monitoring/prometheus.azure.yml` est un exemple avec un nom d'hôte
substitutif, pas une configuration de production prête à l'emploi. Il faut
remplacer cette valeur et vérifier l'accessibilité réseau, TLS et les
contrôles d'accès avant tout scrape distant. Aucun déploiement Azure n'est
effectué par les validations locales.

## État de validation

Les résultats de l'intégration et les preuves machine sont conservés dans
[`evidence/monitoring-integration/phase-1.md`](./evidence/monitoring-integration/phase-1.md)
et [`evidence/monitoring-integration/phase-2.md`](./evidence/monitoring-integration/phase-2.md).
La datasource Grafana a répondu `OK`, le dashboard provisionné a rendu neuf
panneaux, la cible Prometheus est restée `UP` et les requêtes synthétiques ont
fait évoluer le compteur de matching à 4. Une capture du dashboard et les
réponses d'API sont archivées dans le dossier de preuves.

La dernière suite locale intégrée sous Python 3.11.13 compte 180 tests réussis,
2 ignorés, 1 avertissement
et 82 % de couverture. Le package ZIP a été construit et installé dans un
environnement isolé Python 3.11 ; ses smoke tests et `/metrics` ont réussi et
son SHA-256 a été vérifié. Ces résultats sont locaux : ils ne signifient pas
qu'un déploiement Azure a eu lieu.

Depuis cette validation, la PR SonarCloud #13 a obtenu une Quality Gate verte
sur son run CI #9 et la Web App F1 a été créée en Denmark East. Ces preuves ne
couvrent pas encore le commit consolidé avec monitoring. L'identité OIDC Azure
et les paramètres GitHub sont configurés, et les changements de la PR #13 sont
intégrés localement. Le pipeline final et le déploiement restent à valider.
Prometheus et Grafana restent des
composants locaux ; seul l'endpoint `/metrics` est prévu dans le backend Azure.
