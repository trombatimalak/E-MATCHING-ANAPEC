# Intégration continue

Le workflow `.github/workflows/ci.yml` valide le projet sous Linux avec Python
3.11. Le déploiement réel reste désactivé par défaut. SonarQube est le seul
contrôle nécessitant un service externe et des identifiants ; leur absence fait
échouer explicitement le job et bloque la chaîne de livraison.

## Déclencheurs

Le pipeline s'exécute pour :

- un push sur `feature/cicd-azure` ;
- un push sur `main` ;
- une pull request dont la branche cible est `main` ;
- un lancement manuel avec `workflow_dispatch`.

La PR #13 ajoute aussi `integration/cicd-quality-mlops` comme cible de pull
request. L'équipe a autorisé l'intégration de ses changements dans la branche
consolidée.

Pour tester la branche d'intégration sans déploiement, ouvrir **Actions > CI >
Run workflow**, sélectionner `integration/cicd-quality-mlops` et lancer le
workflow. Le job Azure ne peut pas déployer lors d'un `workflow_dispatch` et
reste en plus limité aux push sur `main` avec `AZURE_DEPLOY_ENABLED=true`.

Les exécutions concurrentes d'une même référence sont regroupées et l'ancienne
exécution est annulée lorsqu'une nouvelle révision est publiée. Les permissions
du jeton GitHub sont limitées à `contents: read`.

## Jobs et dépendances

```text
quality ──┐
          ├──> sonarqube ─────────┐
tests ────┤                        │
          ├──> performance ───────┤
          ├──> model-selection ───┼──> Azure package ──> Azure deploy
          └──> production-smoke ──┘                      (désactivé)
```

`quality` et `tests` s'exécutent en parallèle. Les quatre validations suivantes
ne démarrent que si ces deux jobs réussissent. Le workflow Azure réutilisable
n'est appelé que si `sonarqube`, `performance`, `model-selection` et
`production-smoke` réussissent tous. Un job obligatoire en échec ou ignoré
empêche donc le packaging et le déploiement.

### Quality

Ce job installe `requirements-dev.txt`, puis le paquet en mode éditable sans
résoudre une seconde fois ses dépendances. Ce mode conserve l'accès aux jeux de
test du dépôt ; seul le job de production installe un wheel. Le job exécute :

```bash
python -m pip check
python -m ruff check --no-cache .
python -m black --check src tests scripts deployment performance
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

`coverage.xml` et `pytest-report.xml` correspondent exactement aux chemins
déclarés dans `sonar-project.properties`. L'étape d'upload utilise `always()`
pour conserver les rapports disponibles même lorsque Pytest échoue.

### SonarQube

Le job récupère `test-reports`, utilise l'historique Git complet et lance
`SonarSource/sonarqube-scan-action@v9.0.0`. Le scanner attend réellement le
Quality Gate pendant au plus 300 secondes avec
`sonar.qualitygate.wait=true`. Un état rouge, une erreur du serveur ou un délai
dépassé fait échouer le job.

Configuration GitHub requise :

- variable `SONAR_HOST_URL` : URL HTTPS joignable depuis un runner GitHub ;
- secret `SONAR_TOKEN` : jeton d'analyse du projet
  `trombatimalak_E-MATCHING-ANAPEC` ;
- `sonar.organization=trombatimalak` dans `sonar-project.properties`, intégré
  depuis la PR #13.

Dans SonarQube, créer ou affecter au projet un Quality Gate portant sur le
nouveau code : couverture ≥ 80 %, bugs = 0, vulnérabilités = 0 et duplication
≤ 3 %. Définir aussi la période de nouveau code adaptée à la branche de
référence. Ces paramètres serveur ne peuvent pas être créés par ce workflow et
doivent être capturés dans le compte rendu.

### Performance

Le job installe Java 21 et Apache JMeter 5.6.3 après vérification SHA-512. Il
contrôle le JMX avant exécution et refuse toute cible autre que
`http://127.0.0.1:8000`. L'API installée avec `requirements.txt` démarre via
`deployment/startup.sh` et `EMATCHING_MODEL=none`.

Après un smoke test local, JMeter produit le JTL et le rapport HTML, puis
`performance/check_results.py` impose un taux d'erreur ≤ 1 % et un P95 ≤
500 ms. Le trap shell arrête toujours Uvicorn. Aucun trafic n'est envoyé à
Azure ou à une API distante.

### Model selection

Le job Python 3.11 installe `requirements-mlops.txt`, puis le projet avec
`--no-deps`. Il exécute la sélection `none` avec une base SQLite, des artefacts
MLflow et un dossier de sortie sous `RUNNER_TEMP`. Les preuves historiques du
dépôt ne sont donc jamais réécrites. Le seuil NDCG@5 ≥ 0,60 est lu depuis
`config/validation.toml` ; les codes 1 et 2 font échouer le job naturellement.
Qwen3, PyTorch et Transformers ne sont pas installés.

### Production smoke

Ce job installe uniquement `requirements.txt`, construit le wheel, vérifie ses
sept ressources runtime et installe le paquet. Il copie ensuite uniquement les
scripts de démarrage et de smoke test dans un répertoire sous `RUNNER_TEMP`.
L'import du paquet et le démarrage de l'API ont donc lieu hors du dépôt.

Le job contrôle aussi que Streamlit, PyTorch, Transformers et Sentence
Transformers ne sont pas installés. Il lance l'API avec
`EMATCHING_MODEL=none`, attend au maximum 60 secondes et teste `/health`,
`/ready`, `/docs`, `/openapi.json`, `/api/v1/models/info`, la prédiction
synthétique et `/metrics`. Le contrôle Prometheus refuse aussi la présence de
l'identifiant synthétique dans les métriques. Un trap shell arrête le serveur
même en cas d'échec.

## Artefacts

- `test-reports` : `coverage.xml` et `pytest-report.xml`, conservés 14 jours ;
- `production-smoke-logs` : `api.log`, conservé 14 jours.
- `performance-reports` : JTL, rapport HTML JMeter et log Uvicorn ;
- `model-selection` : métriques, configuration et poids sélectionnés, journal,
  base SQLite et artefacts MLflow ;
- `azure-deployment-package` : ZIP validé et fichier SHA-256 associé.

Les étapes d'upload utilisent `always()` et tentent donc de publier les fichiers
disponibles même si la validation précédente a échoué. L'absence d'un fichier
n'efface pas l'échec qui l'a causé.

Après réussite de toutes les validations obligatoires, le workflow réutilisable
construit `azure-deployment-package`. Le ZIP publié est installé dans un
environnement Python 3.11 neuf, soumis aux smoke tests et vérifié par SHA-256.
Le ZIP et son empreinte sont transférés ensemble ; l'empreinte est de nouveau
vérifiée après téléchargement, avant toute authentification Azure.

## Critères de réussite

Le pipeline est réussi uniquement si :

- les verrous de développement et de production s'installent sur Linux ;
- `pip check`, Ruff et Black réussissent ;
- Pytest réussit et produit les deux rapports ;
- le Quality Gate SonarQube est vert ;
- les seuils JMeter sont atteints sur l'API locale ;
- la sélection MLflow franchit le seuil NDCG@5 ;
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

## Dernière validation GitHub disponible

Le run CI #9, ID `50697977385`, a réellement réussi le 21 décembre 2026 sur le
commit `5bc423d` de la PR #13 : Quality, Tests, SonarQube Cloud, JMeter, MLflow,
Production smoke et packaging Azure sont verts. Le job de déploiement est
`skipped`, conformément aux garde-fous. Le Quality Gate SonarCloud est
`PASSED`, avec zéro nouvelle issue et zéro hotspot de sécurité. Pytest rapporte
174 tests réussis, 3 ignorés et 82 % de couverture ; JMeter rapporte 0 erreur
et un P95 de 5 ms ; MLflow rapporte une NDCG@5 test de 0,656.

Ce run valide la branche SonarCloud basée sur `35c42ff`, pas encore le commit
consolidé avec monitoring ni le smoke test étendu. Une nouvelle exécution
GitHub complète sera donc obligatoire après intégration.
