# Exécution de l'API en production

Le point d'entrée ASGI est `ematching.api.app:app`. Le lanceur de production
`deployment/startup.sh` exécute Uvicorn sans rechargement automatique, écoute
sur toutes les interfaces, active les journaux d'accès sans couleurs et transmet
directement les signaux d'arrêt au serveur.

## Installation et démarrage

Python 3.11 et une installation du paquet sont requis :

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install --no-deps .
.venv/bin/python -m pip check

PORT=8000 PYTHON_BIN=.venv/bin/python deployment/startup.sh
```

La commande Uvicorn équivalente est :

```bash
python -m uvicorn ematching.api.app:app \
  --host 0.0.0.0 --port 8000 --workers 1 \
  --log-level info --access-log --no-use-colors \
  --timeout-graceful-shutdown 30
```

Le script utilise `exec` : Uvicorn reçoit directement `SIGTERM` et `SIGINT`,
termine les requêtes en cours dans le délai configuré et retourne son propre
code de sortie.

## Variables d'environnement

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `PORT` | `8000` | Port d'écoute, entre 1 et 65535. |
| `PYTHON_BIN` | `python3` | Interpréteur de l'environnement où le paquet est installé. |
| `WEB_CONCURRENCY` | `1` | Nombre de processus Uvicorn. Chaque processus charge son moteur. |
| `UVICORN_LOG_LEVEL` | `info` | Niveau `critical`, `error`, `warning`, `info`, `debug` ou `trace`. |
| `UVICORN_GRACEFUL_TIMEOUT` | `30` | Délai d'arrêt propre en secondes. |
| `EMATCHING_MODEL` | `none` dans l'API actuelle | Modèle d'embeddings à choisir explicitement pour la production. |
| `EMATCHING_DATABASE_URL` | non définie | Active la persistance PostgreSQL lorsqu'elle est configurée. |

Ne pas définir `EMATCHING_DATABASE_URL` pour un smoke test local sans base.
Le choix final de `EMATCHING_MODEL` appartient à la configuration du
déploiement. Le lanceur ne le force pas et ne change pas la valeur par défaut
actuelle de l'API.

## Smoke tests

Le script n'utilise que la bibliothèque standard Python. Il attend la
disponibilité de `/health`, puis contrôle `/ready`, `/docs`, `/openapi.json`,
`/api/v1/models/info`, une prédiction avec un profil entièrement synthétique et
`/metrics`. Il vérifie aussi que les métriques n'exposent pas l'identifiant du
profil synthétique :

```bash
.venv/bin/python deployment/smoke_tests.py \
  --base-url http://127.0.0.1:8000 \
  --request-timeout 5 \
  --wait-timeout 30
```

`EMATCHING_API_URL` peut remplacer `--base-url`. Une route indisponible, une
réponse inattendue, un délai dépassé ou une recommandation invalide produit un
message `FAIL` et un code de sortie `1`.

## Validation locale légère

Dans un terminal :

```bash
EMATCHING_MODEL=none PORT=8000 PYTHON_BIN=.venv/bin/python \
  deployment/startup.sh
```

Dans un autre terminal, lancer les smoke tests ci-dessus. `none` évite le
téléchargement de Qwen et de PyTorch pendant cette validation ; il ne constitue
pas le choix du modèle de production.

## Commandes prévues pour GitHub Actions sous Linux

Le futur workflow pourra exécuter les commandes suivantes sur Python 3.11,
sans que ce document crée le workflow :

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m pip install --no-deps -e .
python -m pip check
python -m pytest -q
python -m ruff check --no-cache .
python -m black --check src tests scripts deployment
git diff --check

EMATCHING_MODEL=none PORT=8000 PYTHON_BIN=python deployment/startup.sh &
api_pid=$!
trap 'kill "$api_pid" 2>/dev/null || true; wait "$api_pid" 2>/dev/null || true' EXIT
python deployment/smoke_tests.py --base-url http://127.0.0.1:8000
```

## Route racine et supervision

L'API actuelle n'expose pas `GET /`. Une petite route d'accueil pourrait
retourner le nom de l'API et des liens vers `/docs`, `/health` et `/ready`, mais
son ajout doit être coordonné avec Malak, responsable de `api/app.py` et de
l'instrumentation Prometheus. La supervision intégrée expose désormais
`GET /metrics` ; le smoke test contrôle son format sans démarrer Prometheus ni
Grafana sur Azure.
