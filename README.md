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
- intégration continue : `docs/ci.md`
