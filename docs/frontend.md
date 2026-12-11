# Frontend Streamlit

L'interface Streamlit est un client de l'API FastAPI. Elle ne charge pas le
`Recommender`, Qwen ou PostgreSQL et ne contient aucune seconde logique de
matching.

## Installation

Depuis la racine du projet :

```bash
.venv/bin/python -m pip install -e '.[dev,frontend]'
```

## Démarrage local

Lancer d'abord l'API dans un terminal :

```bash
EMATCHING_MODEL=none .venv/bin/uvicorn ematching.api.app:app --reload
```

Puis lancer le frontend dans un second terminal :

```bash
.venv/bin/streamlit run src/ematching/frontend/app.py
```

L'interface est alors disponible par défaut sur `http://localhost:8501`. L'URL
de l'API est modifiable dans la barre latérale ou par variable d'environnement :

```bash
EMATCHING_API_URL=http://127.0.0.1:8000 \
  .venv/bin/streamlit run src/ematching/frontend/app.py
```

## Parcours disponibles

- profil structuré : compétences, expérience, formation, ville et langues ;
- texte du CV : analyse d'un texte collé ;
- fichier CV : upload PDF ou DOCX de 5 Mio maximum.

La navigation latérale donne aussi accès à l'accueil et à la dernière page de
résultats conservée dans la session Streamlit. L'accueil explique le parcours
en trois étapes et affiche l'état de disponibilité de FastAPI.

Les résultats affichent le classement, l'indice de correspondance, les
compétences communes et celles à compléter. Cet indice n'est pas une probabilité
d'embauche et ne doit pas servir de décision automatique.

Le thème responsive est défini dans `src/ematching/frontend/styles.css`. Cette
feuille locale est incluse dans le package Python et chargée par l'application ;
aucun contenu HTML provenant de l'utilisateur ou de l'API n'y est injecté.

## Limites

- FastAPI doit être démarré séparément ;
- aucun fichier CV n'est conservé par le frontend ;
- les scans sans texte restent refusés, car aucun OCR n'est implémenté ;
- l'authentification et la gestion des comptes restent hors de cette phase.
