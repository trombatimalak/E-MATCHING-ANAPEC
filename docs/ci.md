# Intégration continue

Le workflow `.github/workflows/ci.yml` valide le projet sous Linux avec Python
3.11. Il ne déploie aucune ressource et n'utilise aucun secret.

## Déclencheurs

Le pipeline s'exécute pour :

- un push sur `feature/cicd-azure` ;
- un push sur `main` ;
- une pull request dont la branche cible est `main` ;
- un lancement manuel avec `workflow_dispatch`.

Les exécutions concurrentes d'une même référence sont regroupées et l'ancienne
exécution est annulée lorsqu'une nouvelle révision est publiée. Les permissions
du jeton GitHub sont limitées à `contents: read`.

## Jobs et dépendances

```text
quality ──┐
          ├──> production-smoke ──> Azure package ──> Azure deploy (désactivé)
tests ───┘
```

`quality` et `tests` s'exécutent en parallèle. `production-smoke` ne démarre
que si ces deux jobs ont réussi. Tous les jobs utilisent `ubuntu-24.04` et
Python 3.11, avec un délai maximal propre au job. Chaque job crée son propre
environnement virtuel vide sous `RUNNER_TEMP` avant toute installation.

### Quality

Ce job installe `requirements-dev.txt`, puis le paquet en mode éditable sans
résoudre une seconde fois ses dépendances. Ce mode conserve l'accès aux jeux de
test du dépôt ; seul le job de production installe un wheel. Le job exécute :

```bash
python -m pip check
python -m ruff check --no-cache .
python -m black --check src tests scripts deployment
```

Black et Ruff ne modifient aucun fichier. Une non-conformité fait échouer le
job.

### Tests

Ce job utilise le même environnement de développement verrouillé et exécute :

```bash
python -m pip check
python -m pytest \
  --cov=ematching \
  --cov-report=term-missing \
  --cov-report=xml:coverage.xml \
  --junitxml=pytest-report.xml
```

Il ne fixe aucun seuil de couverture. Les deux intégrations PostgreSQL restent
ignorées lorsque PostgreSQL n'est pas configuré, mais tout autre échec Pytest
fait échouer le job.

### Production smoke

Ce job installe uniquement `requirements.txt`, construit le wheel, vérifie ses
sept ressources runtime et installe le paquet. Il copie ensuite uniquement les
scripts de démarrage et de smoke test dans un répertoire sous `RUNNER_TEMP`.
L'import du paquet et le démarrage de l'API ont donc lieu hors du dépôt.

Le job contrôle aussi que Streamlit, PyTorch, Transformers et Sentence
Transformers ne sont pas installés. Il lance l'API avec
`EMATCHING_MODEL=none`, attend au maximum 60 secondes et teste `/health`,
`/ready`, `/docs` et la prédiction synthétique. Un trap shell arrête le serveur
même en cas d'échec.

## Artefacts

- `test-reports` : `coverage.xml` et `pytest-report.xml`, conservés 14 jours ;
- `production-smoke-logs` : `api.log`, conservé 14 jours.

Les étapes d'upload utilisent `always()` et tentent donc de publier les fichiers
disponibles même si la validation précédente a échoué. L'absence d'un fichier
n'efface pas l'échec qui l'a causé.

Après réussite des trois jobs, le workflow réutilisable de déploiement construit
également `azure-deployment-package`. Le ZIP publié est d'abord installé dans
un environnement Python 3.11 neuf et soumis aux smoke tests sans accès à Azure.
Son job de déploiement reste ignoré par défaut et ses conditions sont
documentées dans `docs/azure_deployment.md`.

## Critères de réussite

Le pipeline est réussi uniquement si :

- les verrous de développement et de production s'installent sur Linux ;
- `pip check`, Ruff et Black réussissent ;
- Pytest réussit et produit les deux rapports ;
- le wheel contient et retrouve ses ressources après installation ;
- l'environnement de production ne contient aucun composant lourd interdit ;
- l'API installée démarre et tous les smoke tests réussissent.

Une validation locale du YAML et des commandes ne remplace pas une exécution
sur un runner GitHub. Le pipeline ne doit être déclaré réussi qu'après un run
GitHub Actions vert.

## Consulter les résultats

Dans GitHub, ouvrir l'onglet **Actions**, choisir le workflow **CI**, puis
sélectionner l'exécution correspondant au commit. Chaque job expose ses étapes
et ses journaux. Les artefacts téléchargeables apparaissent dans la section
**Artifacts** de la page de l'exécution.

## Extensions ultérieures

Les travaux suivants restent volontairement hors de ce premier pipeline :

- analyse SonarQube et politique de couverture, sous la responsabilité d'Imane ;
- suivi d'expériences MLflow ;
- tests de charge JMeter ;
- construction d'image applicative.

Ils devront être ajoutés comme jobs ou workflows distincts, avec leurs propres
dépendances et secrets, sans affaiblir les validations existantes.
