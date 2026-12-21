# E-MATCHING-ANAPEC

Prototype académique de mise en correspondance explicable entre profils et
offres. Le score produit est un indice de correspondance, jamais une probabilité
d'embauche.

## Démarrage de l'API et du frontend

```bash
.venv/bin/python -m pip install -e '.[dev,frontend]'
EMATCHING_MODEL=none .venv/bin/uvicorn ematching.api.app:app --reload
```

Dans un second terminal :

```bash
.venv/bin/streamlit run src/ematching/frontend/app.py
```

- Swagger FastAPI : `http://127.0.0.1:8000/docs`
- Frontend Streamlit : `http://localhost:8501`
- documentation détaillée : `docs/frontend.md`
- environnement reproductible : `docs/environment.md`
- exécution de production et smoke tests : `docs/production.md`
- supervision Prometheus/Grafana : `docs/monitoring.md`
- intégration continue : `docs/ci.md`

## État de livraison DevOps

La consolidation locale inclut CI/CD, MLflow, monitoring et les changements
SonarCloud de la PR #13. Cette PR a obtenu une Quality Gate verte sur son commit
`5bc423d` ; le commit consolidé doit maintenant obtenir son propre verdict. La
Web App Linux Python 3.11 existe sur
un plan F1 gratuit en Denmark East ; l'identité OIDC Azure est créée avec une
portée limitée à cette Web App. Aucun backend n'est encore déployé : les
endpoints distants répondent HTTP 503 tant que la chaîne finale n'a pas été
validée et activée depuis `main`.

## MLOps : sélection de configuration (MLflow)

```bash
python3.11 -m venv .venv-mlops
.venv-mlops/bin/python -m pip install -r requirements-mlops.txt
.venv-mlops/bin/python -m pip install --no-deps -e .
.venv-mlops/bin/python -m pip check
.venv-mlops/bin/python scripts/train_and_select.py --models none
```

Le script compare les configurations du moteur sur un jeu de validation
(`data/processed/val_grid.csv`), retient la meilleure NDCG@5, l'évalue une seule
fois sur le test et renvoie 0 (seuil atteint), 1 (seuil non atteint) ou 2
(configuration ou grille invalide). Les preuves sont dans `models/` (référence
`none`, reproductible par la CI) et `reports/` (comparaison Qwen3, export des
runs). La configuration retenue n'est pas adoptée automatiquement en production.

- interface MLflow :
  `.venv-mlops/bin/mlflow ui --backend-store-uri sqlite:///mlflow.db`
- documentation détaillée : `docs/mlops.md`
