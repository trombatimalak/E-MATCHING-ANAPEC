# MLOps : sélection de configuration et suivi MLflow

## Objectif

Choisir la configuration du moteur de matching (moteur, modèle d'embeddings,
pondérations) de façon **reproductible et traçable**, sans regarder le jeu de
test pendant le choix, puis bloquer la livraison si la configuration retenue
n'atteint pas un niveau minimal sur le test.

Le moteur évalué est le seul moteur du projet (`SemanticEngine`, utilisé par le
`Recommender`) ; les métriques sont celles de `ematching.evaluation`
(`evaluate_rankings`). Les scores sont des **indices de correspondance**
mesurés avec des labels provisoires (« silver »), jamais des probabilités
d'embauche.

La configuration retenue **n'est pas adoptée automatiquement** :
`config/matching.toml`, `config/business_rules.toml`, le `Recommender` et l'API
restent inchangés. Son adoption est une décision d'équipe.

## Séparation train / validation / test

| Jeu | Fichier | Contenu | Rôle |
|---|---|---|---|
| Train | `pairs.csv` (`split == train`) | 210 profils, 102 offres, 1 254 paires | apprentissage des pondérations |
| Validation | `val_grid.csv` | 42 profils train × 102 offres train = 4 284 paires | **choix** de la configuration |
| Test | `test_grid.csv` | 90 profils × 48 offres = 4 320 paires | **contrôle final**, une seule fois |

- `pairs.csv` ne contenait que train et test. `scripts/build_validation_grid.py`
  réserve environ 20 % des profils train (42/210), avec une graine fixe (42) et
  un tirage stratifié par métier visé : même fonction `assign_split` et même
  `silver_label` que `scripts/build_pairs.py` (importées, pas recopiées).
  `pairs.csv` et `test_grid.csv` ne sont pas régénérés.
- Labels de validation : 3 570 non pertinents (83,3 %), 579 partiels (13,5 %),
  135 pertinents (3,2 %) ; 41 profils sur 42 ont au moins une offre pertinente.
- **Fuite évitée** : 251 des 1 254 paires train concernent un profil de
  validation. Elles sont retirées avant l'apprentissage des pondérations
  (`learn_relevance_weights(..., excluded_profiles=...)`) : 1 003 paires
  restent. `scripts/tune_weights.py` garde son comportement d'origine.
- Validation et test n'ont aucun profil ni aucune offre en commun (vérifié par
  les tests et à chaque exécution).
- Limite : les profils de validation sont classés sur des offres train, qui ont
  servi (avec d'autres profils) à apprendre les pondérations. Il n'y a pas de
  fuite de profil, mais la validation n'est pas totalement indépendante côté
  offres.
- Les chiffres de validation et de test ne sont pas comparables entre eux :
  plus d'offres (102 contre 48) donnent plus d'offres pertinentes par profil
  (P@5 maximale possible : 0,633 en validation, 0,271 en test).

## Configurations comparées

Ordre de déclaration (il sert aussi à départager une égalité) :

1. recouvrement : part des compétences requises identiques ;
2. pour chaque modèle passé avec `--models` (`none` = règles sans embeddings,
   `qwen3-0.6b`, `e5-small`…) : pondérations **a priori**
   (`config/matching.toml`), puis pondérations **apprises** (régression
   logistique de `ml_ranker.learn_weights` sur le train sans la validation).

Toutes sont évaluées à la **force de contexte α de production**, lue dans
`config/business_rules.toml` (0,3 actuellement). α est une décision métier :
les labels provisoires ignorent la ville, le contrat et le niveau du poste, donc
une sélection sur α choisirait α = 0 par construction. Les valeurs passées avec
`--context-strengths` produisent des runs **informatifs** (tag MLflow
`informative=true`), affichés mais **jamais retenus**.

Les pondérations apprises ne remplacent jamais `config/matching_learned_*.toml` :
elles sont enregistrées dans les artefacts MLflow (`weights.json`) et, si elles
sont retenues, dans `selected_weights.toml`.

## Métrique de sélection et seuils

`config/validation.toml` :

- métrique de sélection : **NDCG@5** sur la validation ; en cas d'égalité, la
  première configuration déclarée est retenue (annoncé dans le log) ;
- seuil minimal sur le test : **NDCG@5 ≥ 0,60**.

> **Statut : seuil retenu par l'équipe.** Pour référence, la base sans
> embeddings mesurée par `scripts/evaluate_matching.py --models none` le
> 20/12/2026 donne NDCG@5 0,656 (règles a priori) et 0,673 (recouvrement).

Seule la configuration retenue est évaluée sur le test (run `final_test`) ; le
test ne sert jamais à choisir.

### Codes de sortie

Alignés sur `performance/check_results.py` (branche
`feature/quality-performance`) :

| Code | Signification |
|---|---|
| 0 | seuils du test atteints |
| 1 | au moins un seuil du test non atteint (message `ÉCHEC` et raisons) |
| 2 | configuration ou grille invalide ou introuvable (message `ERREUR` sur la sortie d'erreur, rien n'est évalué ni enregistré) |

Une grille est invalide si une colonne manque, si un label n'est pas 0, 1 ou 2,
si une paire est en double, si la grille n'est pas complète (profils × offres),
si un identifiant est inconnu, ou si validation et test partagent des profils ou
des offres.

## Résultats mesurés le 20/12/2026

Poste Windows, Python 3.14.2, MLflow 3.18.2, torch 2.15.0+cpu. Commit de base
`d011339`, avec les changements de cette phase non commités au moment des
exécutions (`git_dirty: true` dans les fichiers JSON). `models/` a ensuite été
régénéré au commit `913e6ea` pour mettre à jour le statut du seuil : chiffres
identiques.

### Référence reproductible par la CI (`--models none`)

Commande : `python scripts/train_and_select.py --models none --context-strengths 0`.
Validation : 42 profils × 102 offres ; P@5 maximale possible = 0,633.

| Configuration | P@5 | R@5 | MRR | NDCG@5 | Rôle |
|---|---|---|---|---|---|
| recouvrement, α=0,3 | 0,405 | 0,658 | 0,756 | 0,717 | sélection |
| **règles a priori, α=0,3** | 0,424 | 0,711 | 0,821 | **0,746** | sélection |
| règles apprises, α=0,3 | 0,400 | 0,679 | 0,805 | 0,691 | sélection |
| recouvrement, α=0 | 0,419 | 0,699 | 0,756 | 0,720 | info |
| règles a priori, α=0 | 0,433 | 0,735 | 0,832 | 0,756 | info |
| règles apprises, α=0 | 0,443 | 0,753 | 0,856 | 0,748 | info |

- Configuration retenue : **règles a priori, α = 0,3** (la configuration
  actuelle de production).
- Test (90 profils × 48 offres, P@5 maximale possible 0,271) : P@5 0,229,
  R@5 0,871, MRR 0,623, **NDCG@5 0,656** ≥ 0,60 : **code de sortie 0**.
- Échec volontaire (`config` temporaire avec NDCG@5 ≥ 0,99) :
  `NDCG@5 = 0.656 < seuil minimal 0.99`, **code de sortie 1**, `models/`
  inchangé.

### Comparaison none / Qwen3 (éléments de décision, non tranchée)

Commande : `python scripts/train_and_select.py --models none qwen3-0.6b
--context-strengths 0 --output-dir reports/qwen3 --experiment-name
ematching-selection-qwen3` (572 s).

| Configuration (α=0,3) | P@5 | R@5 | MRR | NDCG@5 val. | s/profil |
|---|---|---|---|---|---|
| règles a priori | 0,424 | 0,711 | 0,821 | 0,746 | ≈ 0,003 |
| hybride Qwen3 a priori | 0,429 | 0,722 | 0,815 | **0,761** | ≈ 1,98 |
| hybride Qwen3 appris | 0,376 | 0,648 | 0,725 | 0,656 | ≈ 1,95 |

- Retenue dans ce run : hybride Qwen3 a priori, α = 0,3. Test : P@5 0,233,
  R@5 0,896, MRR 0,616, NDCG@5 0,690 (identiques aux chiffres du HANDOVER P2).
- Écart en validation : **+0,015 de NDCG@5** pour Qwen3, sur 42 profils
  seulement, pour un temps par profil **de l'ordre de 700 fois plus long**
  (≈ 2 s contre ≈ 0,003 s).
- torch est exclu de l'image de production actuelle (contrôle du job
  `production-smoke` de la branche `feature/cicd-azure`).
- `docs/azure_deployment.md` indique que `EMATCHING_MODEL=none` n'est pas un
  choix définitif de production. **Le choix none / Qwen3 reste une décision
  d'équipe** : ce document n'en tranche pas.

### Évaluation humaine `gold_100`

`python scripts/evaluate_gold.py --mlflow` puis
`python scripts/evaluate_gold.py --models qwen3-0.6b --mlflow`.
100 paires humaines (notes 0/1/2 : 44/48/8), dont 25 paires de test ; IC 95 %
par bootstrap (1 000 tirages).

| Configuration | Spearman [IC 95 %] | AUC≥1 [IC 95 %] | AUC=2 | Spearman test |
|---|---|---|---|---|
| labels provisoires | 0,894 [0,83 ; 0,95] | 0,973 [0,94 ; 1,00] | 0,893 | 0,984 |
| recouvrement | 0,464 [0,28 ; 0,60] | 0,692 [0,61 ; 0,77] | 0,939 | 0,516 |
| règles sans contexte | 0,397 [0,20 ; 0,56] | 0,665 [0,56 ; 0,76] | 0,958 | 0,237 |
| règles + contexte | 0,374 [0,17 ; 0,54] | 0,662 [0,55 ; 0,76] | 0,952 | 0,242 |
| Qwen3 a priori | 0,512 [0,33 ; 0,66] | 0,755 [0,65 ; 0,85] | 0,954 | 0,486 |
| Qwen3 a priori + contexte | 0,460 [0,27 ; 0,61] | 0,722 [0,62 ; 0,82] | 0,950 | 0,407 |
| Qwen3 appris | 0,408 [0,21 ; 0,58] | 0,685 [0,58 ; 0,78] | 0,961 | 0,357 |
| Qwen3 appris + contexte | 0,344 [0,14 ; 0,52] | 0,647 [0,53 ; 0,75] | 0,942 | 0,248 |

Les chiffres Qwen3 sont identiques à ceux du HANDOVER P2. Les intervalles se
chevauchent largement : avec 100 paires, les écarts restent incertains. AUC=2
repose sur 8 paires seulement.

## Commandes

```bash
python scripts/build_validation_grid.py                 # une fois : val_grid.csv
python scripts/train_and_select.py --models none        # référence (CI)
python scripts/train_and_select.py --models none --context-strengths 0
python scripts/train_and_select.py --models none qwen3-0.6b \
    --output-dir reports/qwen3 --experiment-name ematching-selection-qwen3
python scripts/train_and_select.py --no-mlflow --output-dir /tmp/selection
python scripts/evaluate_gold.py --mlflow                 # gold_100 dans MLflow
python scripts/export_mlflow_runs.py                     # reports/mlflow_runs.csv
```

Options de `train_and_select.py` : `--models`, `--context-strengths`,
`--config`, `--val-grid`, `--test-grid`, `--output-dir` (défaut `models/`),
`--tracking-uri` (défaut `sqlite:///<projet>/mlflow.db`), `--experiment-name`
(défaut `ematching-selection`), `--no-mlflow`.

Interface MLflow (Windows, PowerShell, depuis la racine du projet) :

```powershell
.\.venv\Scripts\mlflow.exe ui --backend-store-uri sqlite:///mlflow.db --port 5000
```

puis `http://127.0.0.1:5000`. MLflow 3.18 refuse le stockage par fichier
(`./mlruns` comme base de suivi) : la base est sqlite (`mlflow.db`) et les
artefacts sont dans `mlruns/`. Ces deux éléments sont ignorés par git ;
`reports/mlflow_runs.csv` en garde une copie lisible.

## Structure des sorties versionnées

```text
models/                       # référence reproductible par la CI (--models none)
  selected_config.json        # moteur, modèle, poids, α et sa provenance,
                              # métrique, scores validation et test, seuils,
                              # données (sha256), commit git, date
  metrics.json                # tableau complet de validation, test, seuils
  selected_weights.toml       # pondérations retenues (format config/matching.toml)
reports/
  qwen3/                      # mêmes fichiers pour le run none + qwen3-0.6b
  mlflow_runs.csv             # export des runs (selection, selection-qwen3, gold)
```

Expériences MLflow : `ematching-selection` (référence none),
`ematching-selection-qwen3` (comparaison), `ematching-gold` (un run
`gold_100` par configuration, tag `evaluation=gold_100`).

## Intégration GitHub Actions pour Safia

### Dépendances

- Ajouter un extra optionnel dans `pyproject.toml` :
  `mlops = ["mlflow==3.18.2"]` (version testée localement ; le style du dépôt
  fige les versions exactes).
- Générer un verrou dédié, par exemple
  `pip-compile --extra=dev --extra=mlops --no-emit-index-url
  --no-emit-trusted-host --output-file=requirements-mlops.txt --strip-extras
  pyproject.toml`, avec Python 3.11.
- **MLflow ne doit pas aller dans `requirements.txt`** (image de production) ni
  dans `requirements-dev.txt` : la suite pytest passe sans MLflow (le seul test
  qui l'utilise est ignoré par `pytest.importorskip`).
- scipy est utilisé par `scripts/evaluate_gold.py` : il est déjà déclaré
  explicitement (`scipy==1.17.1`) sur `feature/cicd-azure`, il doit le rester.
- Testé avec Python 3.14.2 et 3.12.15 (suite pytest complète et
  `train_and_select.py --models none`, code 0).
- Vérifié en Python 3.11 (version de la CI) sur une copie propre de la
  branche (exécution de Soukaina) : 152 tests réussis, 4 ignorés sans
  MLflow ; `train_and_select.py --models none` : code 0 avec le seuil 0,60,
  code 1 avec un seuil de 0,99, code 2 avec une configuration invalide.
- La compatibilité de `mlflow==3.18.2` avec les versions figées de la CI
  (numpy 2.4.6, pandas 3.1.2) sera confirmée par la génération du verrou.

### Job CI intégré

```yaml
  model-selection:
    name: Model selection (MLflow)
    needs:
      - quality
      - tests
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    steps:
      - name: Check out repository
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Set up Python 3.11
        uses: actions/setup-python@v7
        with:
          python-version: "3.11"
          cache: pip
          cache-dependency-path: requirements-mlops.txt

      - name: Create isolated virtual environment
        run: |
          python -m venv "$RUNNER_TEMP/venv"
          echo "$RUNNER_TEMP/venv/bin" >> "$GITHUB_PATH"

      - name: Install locked MLOps environment
        run: |
          python -m pip install -r requirements-mlops.txt
          python -m pip install --no-deps -e .
          python -m pip check

      - name: Select configuration and check test thresholds
        run: |
          set -euo pipefail
          output_dir="$RUNNER_TEMP/model-selection"
          tracking_uri="sqlite:///$RUNNER_TEMP/mlflow.db"
          cd "$RUNNER_TEMP"
          python "$GITHUB_WORKSPACE/scripts/train_and_select.py" \
            --models none \
            --output-dir "$output_dir" \
            --tracking-uri "$tracking_uri" \
            --experiment-name ematching-ci-selection \
            2>&1 | tee "$RUNNER_TEMP/model-selection.log"

      - name: Upload model selection evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v7
        with:
          name: model-selection
          path: |
            ${{ runner.temp }}/model-selection/
            ${{ runner.temp }}/model-selection.log
            ${{ runner.temp }}/mlflow.db
            ${{ runner.temp }}/mlruns/
            ${{ runner.temp }}/mlartifacts/
          if-no-files-found: warn
          retention-days: 14
```

- Le job échoue automatiquement si le script renvoie un code non nul (1 ou 2).
- `if: always()` conserve les preuves même en cas d'échec.
- Le job dépend de `quality` et `tests`. Son succès est ensuite exigé, avec
  SonarQube, JMeter et `production-smoke`, avant le packaging Azure.
- Toutes les nouvelles preuves sont écrites sous `RUNNER_TEMP` ; les résultats
  historiques versionnés dans `models/` et `reports/` restent inchangés.
- **Qwen3 ne tourne pas en CI** : torch est interdit dans l'environnement de
  production et trop lourd pour la CI ; seule la référence `--models none` est
  reproduite. La comparaison Qwen3 (`reports/qwen3/`) est faite localement.

## Limites et décisions ouvertes

- Seuil NDCG@5 ≥ 0,60 : seuil retenu par l'équipe.
- Labels provisoires : ils ignorent le contexte ; α et ses poids restent des
  décisions métier.
- Choix none / Qwen3 pour la production : décision d'équipe.
- Validation sur 42 profils : les écarts de l'ordre de 0,01 sont fragiles.
- Vérifié en Python 3.11 (version de la CI) sur une copie propre de la
  branche (exécution de Soukaina) : 152 tests réussis, 4 ignorés sans
  MLflow ; `train_and_select.py --models none` : code 0 avec le seuil 0,60,
  code 1 avec un seuil de 0,99, code 2 avec une configuration invalide.
  Python 3.12.15 a aussi été testé (153 tests réussis, sélection identique,
  code 0).
