# Déploiement continu Azure App Service

Cette livraison cible la Web App Linux Python 3.11
`ematching-anapec-api-dev`, créée sur le plan gratuit F1
`asp-ematching-anapec-dev` en Denmark East. Le déploiement reste désactivé tant
que la variable GitHub `AZURE_DEPLOY_ENABLED` n'est pas explicitement égale à
`true`.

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

La Web App est configurée avec :

```text
SCM_DO_BUILD_DURING_DEPLOYMENT=true
```

Oryx trouve `requirements.txt` à la racine du ZIP, installe les dépendances
verrouillées, puis installe le wheel référencé par un chemin relatif. Aucun
environnement virtuel local n'est inclus dans l'archive.

Commande de démarrage Azure :

```bash
bash deployment/startup.sh
```

Le script lit le port injecté par App Service et démarre
`ematching.api.app:app` sur `0.0.0.0`, sans rechargement automatique. Les
valeurs recommandées pour le plan léger sont `WEB_CONCURRENCY=1`,
`UVICORN_LOG_LEVEL=info` et `UVICORN_GRACEFUL_TIMEOUT=30`.

`EMATCHING_MODEL=none` peut servir à la première validation technique sans
Qwen. Ce n'est pas un choix définitif de production : le modèle final sera
configuré après validation MLflow. Ne pas définir `EMATCHING_DATABASE_URL`
tant que PostgreSQL cloud n'est pas disponible.

`deployment/startup.sh` se trouve bien sous `deployment/` à la racine du ZIP.
Le script est POSIX, donc `sh` fonctionnerait également, mais la documentation
reprend la commande réellement enregistrée dans App Service.

`ENABLE_ORYX_BUILD` et `WEBSITE_RUN_FROM_PACKAGE` ne sont pas définis. Cette
absence est volontaire : le ZIP doit être construit par Oryx afin d'installer
le verrou et le wheel, et ne doit pas être monté comme un package déjà prêt à
l'exécution.

## Configuration OIDC et GitHub

Une identité managée dédiée `id-ematching-anapec-github-dev` existe en Denmark
East. Sa fédération accepte uniquement le sujet GitHub suivant :

```text
repo:trombatimalak/E-MATCHING-ANAPEC:ref:refs/heads/main
```

L'audience est `api://AzureADTokenExchange`. L'identité possède uniquement le
rôle `Website Contributor` au niveau de la Web App cible. Aucun secret client
n'a été créé.

Les secrets GitHub suivants sont renseignés avec les identifiants non publiés
de cette identité et de l'abonnement :

- `AZURE_CLIENT_ID` ;
- `AZURE_TENANT_ID` ;
- `AZURE_SUBSCRIPTION_ID`.

Les variables suivantes sont également configurées :

- `AZURE_WEBAPP_NAME` : nom exact de la Web App existante ;
- `AZURE_WEBAPP_URL` : URL HTTPS, sans chemin, par exemple l'URL attribuée par
  Azure ;
- `AZURE_DEPLOY_ENABLED` : conserver `false` jusqu'à la validation complète.

Quand la ressource, Oryx, la commande de démarrage, l'identité fédérée, les
secrets et les variables auront tous été vérifiés, passer
`AZURE_DEPLOY_ENABLED` à `true`. Le workflow utilisera `azure/login` avec OIDC,
déploiera le ZIP avec `azure/webapps-deploy`, puis exécutera
`deployment/smoke_tests.py` contre `AZURE_WEBAPP_URL`. Un échec HTTP ou une
recommandation invalide fera échouer le job.

## État vérifié le 21 décembre 2026

- abonnement `Azure for Students` : actif ;
- Resource Group `rg-ematching-anapec-dev` : existant ;
- plan Linux `asp-ematching-anapec-dev` : F1 Free, une instance ;
- Web App : Running, Python 3.11, HTTPS uniquement, un worker ;
- variables : `EMATCHING_MODEL=none`, `WEB_CONCURRENCY=1`,
  `UVICORN_LOG_LEVEL=info` et build Oryx activé ;
- URL :
  `https://ematching-anapec-api-dev-bpe6bpenhghxgfha.denmarkeast-01.azurewebsites.net` ;
- état applicatif avant déploiement : HTTP 503 sur `/`, `/health`, `/ready` et
  `/docs` ; aucune API n'est donc encore déployée ;
- identité OIDC Azure : créée et limitée à la Web App ;
- secrets et variables GitHub Azure : configurés sans exposer leurs valeurs ;
- déploiement réel : non exécuté.

Le mode `EMATCHING_MODEL=none` est adapté à la démonstration F1 légère, sans
Qwen3 ni PyTorch. Il utilise le moteur explicable existant mais ne constitue pas
le choix définitif de production. La mesure locale du processus après chargement
du package et une prédiction était d'environ 112 Mo de mémoire résidente. Un
seul worker est donc conservé ; le plan F1 peut néanmoins subir des démarrages à
froid et n'offre pas les garanties d'une production réelle.
