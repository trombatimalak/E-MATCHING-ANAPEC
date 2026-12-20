# Déploiement continu Azure App Service

Cette préparation cible une Web App Linux Python 3.11 existante. Elle ne crée
aucune ressource Azure, identité, autorisation ou valeur GitHub. Le déploiement
reste désactivé tant que la variable GitHub `AZURE_DEPLOY_ENABLED` n'est pas
explicitement égale à `true`.

## Architecture du pipeline

Le workflow CI impose toutes les validations obligatoires :

```text
quality + tests
       ├──> sonarqube ─────────┐
       ├──> performance ───────┤
       ├──> model-selection ───┼──> package ──> deploy ──> remote smoke
       └──> production-smoke ──┘       │
                                       └── ZIP + SHA-256
```

Le workflow réutilisable `.github/workflows/deploy-azure.yml` est appelé
uniquement après la réussite de SonarQube, JMeter, MLflow et du smoke test de
production. Le job `package`
construit le ZIP, l'installe dans un environnement Python 3.11 neuf, démarre
l'API depuis son contenu, exécute les smoke tests puis publie exactement ce ZIP
comme artefact `azure-deployment-package`. Le job `deploy` est en plus limité à
un événement `push` sur `main` et à l'activation explicite de
`AZURE_DEPLOY_ENABLED`. Une pull request, un lancement manuel ou la branche de
préparation ne peut donc pas déployer ni tenter une authentification Azure.
Le ZIP et son fichier `ematching-azure.zip.sha256` sont publiés ensemble. Après
téléchargement, l'intégrité est vérifiée avant `azure/login` et avant le
déploiement.

## Contenu du ZIP

Construire l'archive localement avec Python 3.11 :

```bash
PYTHON_BIN=python3.11 deployment/build_azure_package.sh
unzip -l dist/ematching-azure.zip
```

L'archive contient exactement :

- `requirements.txt`, verrou de production complété par le chemin du wheel ;
- `ematching_anapec-*.whl`, paquet et ressources runtime ;
- `deployment/startup.sh`, lanceur Uvicorn.

L'artefact GitHub contient cette archive et son fichier SHA-256 ; le fichier
d'empreinte n'est pas inclus à l'intérieur du ZIP Azure.

Le dépôt, les tests, le code source séparé, les environnements virtuels et les
fichiers de développement ne sont pas déployés. Le wheel unifié conserve le
sous-paquet frontend déjà publié, mais aucune dépendance optionnelle frontend
n'est installée et aucun processus Streamlit n'est lancé. Il contient aussi les
configurations de matching, le lexique et les jeux traités minimaux déclarés
dans `pyproject.toml`.

## Construction Oryx et démarrage

Avant un premier déploiement, configurer la Web App existante avec :

```text
SCM_DO_BUILD_DURING_DEPLOYMENT=1
```

Oryx trouve `requirements.txt` à la racine du ZIP, installe les dépendances
verrouillées, puis installe le wheel référencé par un chemin relatif. Aucun
environnement virtuel local n'est inclus dans l'archive.

Commande de démarrage Azure :

```bash
sh deployment/startup.sh
```

Le script lit le port injecté par App Service et démarre
`ematching.api.app:app` sur `0.0.0.0`, sans rechargement automatique. Les
valeurs recommandées pour le plan léger sont `WEB_CONCURRENCY=1`,
`UVICORN_LOG_LEVEL=info` et `UVICORN_GRACEFUL_TIMEOUT=30`.

`EMATCHING_MODEL=none` peut servir à la première validation technique sans
Qwen. Ce n'est pas un choix définitif de production : le modèle final sera
configuré après validation MLflow. Ne pas définir `EMATCHING_DATABASE_URL`
tant que PostgreSQL cloud n'est pas disponible.

## Configuration GitHub future

Créer les secrets GitHub suivants avec les vraies valeurs de l'identité Azure,
sans secret client :

- `AZURE_CLIENT_ID` ;
- `AZURE_TENANT_ID` ;
- `AZURE_SUBSCRIPTION_ID`.

Créer les variables suivantes :

- `AZURE_WEBAPP_NAME` : nom exact de la Web App existante ;
- `AZURE_WEBAPP_URL` : URL HTTPS, sans chemin, par exemple l'URL attribuée par
  Azure ;
- `AZURE_DEPLOY_ENABLED` : conserver `false` jusqu'à la validation complète.

L'identité Entra devra posséder une fédération OIDC limitée au dépôt et à la
branche `main`, avec le sujet :

```text
repo:trombatimalak/E-MATCHING-ANAPEC:ref:refs/heads/main
```

L'audience recommandée est `api://AzureADTokenExchange`. Accorder uniquement le
rôle nécessaire au déploiement, idéalement `Website Contributor` au niveau de
la Web App cible plutôt qu'au niveau de l'abonnement. Ces opérations restent
bloquées tant que la Web App ne peut pas être créée et ne sont pas exécutées
par ce changement.

Quand la ressource, Oryx, la commande de démarrage, l'identité fédérée, les
secrets et les variables auront tous été vérifiés, passer
`AZURE_DEPLOY_ENABLED` à `true`. Le workflow utilisera `azure/login` avec OIDC,
déploiera le ZIP avec `azure/webapps-deploy`, puis exécutera
`deployment/smoke_tests.py` contre `AZURE_WEBAPP_URL`. Un échec HTTP ou une
recommandation invalide fera échouer le job.

## Blocage actuel

Le quota F1 est nul dans toutes les régions institutionnelles examinées. Aucun
déploiement réel ne peut réussir avant la création autorisée d'une Web App
Linux Python 3.11. L'artefact et le workflow peuvent être validés sans créer de
ressource et sans engager de coût.
