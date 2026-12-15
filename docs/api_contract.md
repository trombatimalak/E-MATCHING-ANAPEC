# Contrat de l'API v1

L'API expose le vrai `Recommender` du projet. Le score renvoyé est un indice de
correspondance explicable entre 0 et 1, pas une probabilité d'embauche.

## Configuration et démarrage

Le moteur est construit une seule fois pendant le démarrage FastAPI. La variable
`EMATCHING_MODEL` choisit le modèle ; sa valeur par défaut, `none`, active le mode
local léger sans embeddings.

```bash
EMATCHING_MODEL=none uvicorn ematching.api.app:app
```

La variable optionnelle `EMATCHING_DATABASE_URL` active la persistance
PostgreSQL. Sans cette variable, l'API reste disponible en mode éphémère. Si elle
est configurée mais que PostgreSQL est indisponible, `/ready` et la prédiction
retournent `503`.

## `GET /health`

Vérifie que le processus HTTP répond, indépendamment du moteur.

```json
{"status": "ok"}
```

## `GET /ready`

Retourne `200` et `{"status": "ready"}` lorsque le moteur est chargé. Retourne
`503` avec un message explicite lorsqu'il est indisponible.

## `GET /api/v1/models/info`

Indique la version du moteur, la configuration du modèle, l'activation des
embeddings et la disponibilité du moteur.

## `POST /api/v1/matching/predict`

Exemple de requête :

```json
{
  "profile": {
    "profile_id": "P-DEMO",
    "skills": ["techniques comptables", "principes budgétaires"],
    "years_experience": 5,
    "education_level": "Bac+5",
    "city": "Fès",
    "languages": ["Français", "Arabe"],
    "contract_preference": ["CDI", "CDD"]
  },
  "limit": 5
}
```

`contract_preference` est optionnel. Lorsqu'il est renseigné, le contrat devient
un critère du contexte v2. `limit` doit être compris entre 1 et 50 et
l'expérience ne peut pas être négative. Les champs inconnus sont refusés. Une
liste de compétences vide est acceptée et produit un avertissement.

Exemple de réponse :

```json
{
  "engine_version": "rule-semantic-v2",
  "profile_id": "P-DEMO",
  "recommendations": [
    {
      "rank": 1,
      "offer_id": "O0001",
      "title": "développeur de base de données",
      "city": "Fès",
      "contract_type": "CDI",
      "score": 0.82,
      "relevance": 0.82,
      "context": 1.0,
      "parts": {
        "skills": 1.0,
        "experience": 0.8,
        "education": 1.0,
        "location": 1.0,
        "level": 0.5,
        "contract": 1.0
      },
      "common_skills": ["techniques comptables"],
      "missing_skills": ["clôture comptable"]
    }
  ],
  "warnings": []
}
```

`score` reste un indice de correspondance. En v2, `relevance` mesure la
pertinence métier avant modulation et `context` agrège la ville, le diplôme, le
niveau du poste et, lorsqu'il est fourni, le contrat souhaité. Le détail de ces
règles est visible dans `parts`.

Les erreurs de validation retournent `422`. Un moteur indisponible retourne
`503`. Une erreur pendant le calcul retourne `500` sans exposer ses détails
internes. Une persistance configurée mais indisponible retourne `503`. Les tests
API injectent un faux moteur et ne chargent ni Qwen ni PyTorch.

## `POST /api/v1/matching/predict-text`

Analyse un CV déjà disponible sous forme de texte avec le vrai
`Recommender.recommend_text(...)`.

```json
{
  "profile_id": "P-TEXT-001",
  "text": "COMPÉTENCES\nTechniques comptables\nEXPÉRIENCE\n...",
  "limit": 5
}
```

- `profile_id` est obligatoire afin que deux analyses ne soient pas enregistrées
  sous l'identifiant générique `CV` du moteur.
- `text` est nettoyé en bordure, ne peut pas être vide et est limité à 50 000
  caractères.
- `limit` reste compris entre 1 et 50.
- Les champs inconnus sont refusés.
- Le parseur masque les e-mails et téléphones avant de construire le profil qui
  peut être persisté.
- La réponse utilise le même `PredictionResponse` que `/predict`.

Une erreur d'analyse retourne `500` avec un message stable. Les comportements
503 du moteur et de la persistance restent identiques à ceux de `/predict`.

## `POST /api/v1/matching/predict-file`

Analyse un CV PDF ou DOCX avec le vrai `Recommender.recommend(...)`. La requête
utilise `multipart/form-data` avec les champs suivants :

- `profile_id` : identifiant obligatoire et non vide du profil ;
- `file` : fichier `.pdf` de type `application/pdf` ou fichier `.docx` de type
  `application/vnd.openxmlformats-officedocument.wordprocessingml.document` ;
- `limit` : nombre optionnel de recommandations, de 1 à 50, avec 5 par défaut.

Exemple :

```bash
curl -X POST http://127.0.0.1:8000/api/v1/matching/predict-file \
  -F 'profile_id=P-CV-001' \
  -F 'limit=5' \
  -F 'file=@cv.pdf;type=application/pdf'
```

Le fichier est limité à 5 Mio. L'extension, le type MIME et la signature du
contenu sont contrôlés avant l'analyse. Une extension ou un MIME non pris en
charge retourne `415`, un contenu incohérent retourne `422` et un fichier trop
volumineux retourne `413`. Un CV scanné sans texte retourne explicitement `422` :
l'OCR reste hors périmètre.

Le fichier temporaire est supprimé après l'analyse, y compris en cas d'erreur.
Seuls le profil extrait et les résultats peuvent être persistés ; le fichier CV
ne l'est pas. La réponse et les comportements `500`/`503` sont identiques aux
autres endpoints de recommandation.
