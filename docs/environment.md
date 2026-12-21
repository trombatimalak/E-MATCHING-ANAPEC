# Environnement Python reproductible

`pyproject.toml` est la source principale des dépendances. Les fichiers
`requirements.txt`, `requirements-dev.txt` et `requirements-mlops.txt` sont des
verrous générés avec pip-tools 7.5.2 sous Python 3.11 ; ils ne doivent pas être
modifiés à la main.

## Version de Python

La version recommandée pour le TP, GitHub Actions et Azure est Python 3.11.
Le projet déclare `>=3.11,<3.13` et a été validé localement avec Python 3.11.13
sur macOS Intel. La baseline historique Python 3.12.10 reste supportée.

NumPy 2.5 et SciPy 1.18 exigent Python 3.12. Les verrous utilisent donc NumPy
2.4.6 et SciPy 1.17.1, versions compatibles Python 3.11 validées par les tests.
SciPy est déclaré explicitement parce que `scripts/evaluate_gold.py` l'importe
directement.

## Structure des dépendances

- dépendances principales : API, parsing CV, matching léger et PostgreSQL ;
- dépendances de supervision : `prometheus-client` pour `/metrics` et `psutil`
  pour la mémoire du processus ;
- extra `dev` : Pytest, couverture, Ruff, Black et HTTPX ;
- extra `frontend` : Streamlit et son client HTTP ;
- extra `nlp` : Sentence Transformers et Transformers. Cet extra installe
  notamment PyTorch et n'est inclus dans aucun verrou léger.

`requirements.txt` contient la fermeture verrouillée de la production backend.
Il n'installe ni Streamlit, ni Pytest, ni les bibliothèques NLP.
`requirements-dev.txt` est autonome et contient production + `dev` + `frontend`,
car la suite de tests couvre aussi Streamlit.

Les nouvelles dépendances de MLflow, du monitoring ou d'autres phases doivent
d'abord être ajoutées au groupe approprié de `pyproject.toml`, après coordination,
puis les verrous doivent être régénérés ensemble.

## Installation de production

Depuis une copie du dépôt :

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install --no-deps .
.venv/bin/python -m pip check
```

La seconde commande construit et installe le projet selon sa structure `src`.
Le wheel contient les offres synthétiques, le référentiel, le lexique et les
configurations indispensables au `Recommender`. Il ne contient pas les jeux de
test, les annotations ou les CV d'exemple.

## Installation de développement et du frontend

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python -m pip check
```

L'installation éditable permet aux tests et aux scripts de travailler directement
avec les données du dépôt. `requirements-dev.txt` inclut le frontend. Pour installer
uniquement les déclarations frontend sans les outils de test :

```bash
.venv/bin/python -m pip install -e '.[frontend]'
```

`psutil` et `prometheus-client` sont des dépendances de production : l'API
importe le module de métriques au démarrage, même lorsque le scrape Prometheus
n'est pas configuré. Ils sont donc présents dans les trois verrous
`requirements*.txt`.

### Psycopg sur Windows, Linux et Azure

La dépendance de production reste `psycopg[binary]==3.3.10`. Cette variante
embarque ses bibliothèques clientes et ne demande ni `libpq` système ni
compilateur ; le verrou publie `psycopg-binary==3.3.10`. PyPI fournit pour
Python 3.11 des roues Windows x64 et Linux manylinux x86_64. C'est la variante
testée dans le conteneur Linux local et adaptée au package Linux Azure actuel.

La variante `psycopg[c]` compile une extension liée au `libpq` système et
nécessite un compilateur, les en-têtes Python et `pg_config`. La variante pure
Python `psycopg` évite l'extension C, mais nécessite aussi un `libpq` système
et est moins performante. Le blocage Smart App Control rapporté sous Windows
concerne la DLL incluse par la variante binaire ; cette intégration ne désactive
ni ne contourne cette protection et ne prétend pas résoudre le blocage Windows.
Toute exception ou installation alternative doit être validée par l'équipe IT
sans contourner les règles de sécurité.

Référence : [guide officiel d'installation Psycopg 3](https://www.psycopg.org/psycopg3/docs/basic/install.html).

## NLP optionnel

L'extra NLP est volontairement séparé :

```bash
.venv/bin/python -m pip install -e '.[nlp]'
```

Cette commande peut télécharger PyTorch et plusieurs centaines de mégaoctets.
Elle n'est requise ni pour les tests API, ni pour `EMATCHING_MODEL=none`. Une
phase NLP dédiée devra produire son propre verrou avant un déploiement avec Qwen.

## Régénération des verrous

Utiliser Python 3.11 et la version fixée de pip-tools dans un environnement
temporaire :

```bash
python3.11 -m venv /tmp/ematching-lock-tools
/tmp/ematching-lock-tools/bin/python -m pip install pip-tools==7.5.2

/tmp/ematching-lock-tools/bin/pip-compile \
  --resolver=backtracking \
  --strip-extras \
  --no-emit-index-url \
  --no-emit-trusted-host \
  --output-file=requirements.txt \
  pyproject.toml

/tmp/ematching-lock-tools/bin/pip-compile \
  --resolver=backtracking \
  --strip-extras \
  --no-emit-index-url \
  --no-emit-trusted-host \
  --extra=dev \
  --extra=frontend \
  --output-file=requirements-dev.txt \
  pyproject.toml
```

Toute régénération doit être suivie des validations production et développement.
Ne pas utiliser `pip freeze` comme source : il inclurait des paquets propres au
poste de travail et ne vérifierait pas la résolution Python 3.11.

## Démarrage

Backend léger, sans Qwen ni PostgreSQL :

```bash
EMATCHING_MODEL=none .venv/bin/uvicorn ematching.api.app:app \
  --host 127.0.0.1 --port 8000
```

Frontend :

```bash
EMATCHING_API_URL=http://127.0.0.1:8000 \
  .venv/bin/streamlit run src/ematching/frontend/app.py
```

## Validation

```bash
.venv/bin/python -m pip check
.venv/bin/pytest -q
.venv/bin/ruff check --no-cache .
.venv/bin/black --check src tests scripts
.venv/bin/python scripts/check_dataset.py
.venv/bin/python scripts/check_samples.py
.venv/bin/python scripts/evaluate_matching.py --models none
.venv/bin/python scripts/evaluate_gold.py
git diff --check
```

Les smoke tests API doivent contrôler `/health`, `/ready`, `/docs` et
`POST /api/v1/matching/predict` avec des données synthétiques.

## macOS et Linux

Les verrous sont sans hash afin que pip choisisse la roue correspondant à la
plateforme. Ils ont été installés et testés sur macOS Intel avec Python 3.11.13.
La validation Linux reste obligatoire dans GitHub Actions avant le déploiement.

Streamlit dépend de `watchdog` sous Linux ; ce paquet est explicitement présent
dans le verrou de développement généré sur macOS. Sur le Mac Intel de validation,
`cryptography` a dû être compilé avec Rust, faute de roue binaire adaptée. Les
plateformes Linux courantes disposent normalement de roues, mais ce point doit
être confirmé par la future CI.
