# E-Matching ANAPEC

Prototype académique de mise en correspondance explicable entre des CV et des
offres d'emploi, construit sur des données synthétiques. Le score calculé est un
indice de correspondance : ce n'est jamais une probabilité d'embauche.

## 1. Problématique

- Les conseillers de l'ANAPEC doivent rapprocher un grand nombre de CV et
  d'offres d'emploi.
- Le tri au cas par cas est long et dépend de la personne qui le fait.
- Le candidat ne sait pas pourquoi une offre lui est proposée plutôt qu'une
  autre.
- Candidats et recruteurs n'utilisent pas les mêmes mots pour décrire une même
  compétence (« Excel » dans un CV, « utiliser un logiciel de tableur » dans une
  offre).

## 2. Objectifs

- Lire des CV au format PDF et Word (DOCX).
- Reconnaître les compétences à l'aide du référentiel européen ESCO.
- Calculer un score explicable pour chaque couple profil-offre.
- Proposer au candidat un Top 5 des offres, avec le détail du score.
- Exposer le service par une API REST et une interface web.
- Tester l'application de façon automatique.

## 3. Fonctionnalités

| Fonctionnalité | Description |
|---|---|
| Import de CV | Lecture des PDF avec pdfplumber et des DOCX avec python-docx. Les CV scannés (sans texte) et l'ancien format `.doc` sont refusés, car il n'y a pas d'OCR. |
| Extraction du profil | Niveau d'études, années d'expérience, ville et langues. Les e-mails et numéros de téléphone sont masqués et ne servent jamais au matching. |
| Compétences ESCO | Reconnaissance en 4 niveaux, du plus sûr au plus large : **exact** (libellé ESCO), **synonyme** (lexique `data/lexicon/skills_synonyms.csv`), **forme** (même compétence écrite autrement), **approché** (faute de frappe, avec rapidfuzz). |
| Top 5 expliqué | Pour chaque offre : le score, la pertinence, le contexte, le détail par critère, les compétences communes et les compétences à développer. |
| API REST | Service FastAPI : recommandation depuis un fichier CV, un texte de CV ou un profil saisi. |
| Interface web | Application Streamlit, cliente de l'API : profil, texte de CV ou fichier PDF/DOCX. |
| Stockage (facultatif) | PostgreSQL 16 avec pgvector, activé seulement si la variable `EMATCHING_DATABASE_URL` est définie. |

### Calcul du score

Le score est calculé en deux temps :

```text
score = pertinence × (1 − α + α × contexte)        avec α = 0,3
```

- **Pertinence** (bon métier ou non) : moyenne pondérée des critères de
  `config/matching.toml` : compétences requises couvertes (0,45), proximité
  sémantique des compétences (0,20, seulement avec un modèle d'embeddings),
  expérience suffisante (0,15) et compétences souhaitées (0,05).
- **Contexte** : moyenne pondérée des critères de `config/business_rules.toml` :
  ville (0,4 ; même région = 0,5), niveau du poste adapté à l'expérience (0,4),
  diplôme (0,2) et contrat souhaité (0,4, seulement si le candidat l'indique).
- **α** (`context_strength` dans `config/business_rules.toml`) est la part
  maximale du score que le contexte peut retirer. Une offre d'un autre métier ne
  passe donc pas devant parce qu'elle est dans la bonne ville.

Les poids sont normalisés automatiquement et modifiables sans toucher au code.
Ne sont jamais utilisés pour le classement : le nom, l'âge, le genre, la photo,
l'e-mail et le téléphone.

## 4. Architecture

```mermaid
flowchart LR
    C[Candidat] --> S[Interface Streamlit]
    S -->|HTTP| A[API FastAPI]
    A --> M[Moteur de matching<br/>Recommender]
    M -.->|facultatif| P[(PostgreSQL<br/>+ pgvector)]
    R[Référentiel ESCO<br/>et offres] --> M
    K[config/*.toml] --> M
```

Le moteur de matching est indépendant de FastAPI et de PostgreSQL : l'API et
l'interface ne font qu'appeler le `Recommender`.

Rôle des principaux modules (`src/ematching/`) :

- `cv_parser.py` : lecture des CV PDF et DOCX, découpage en sections, niveau
  d'études, expérience, ville, langues, masquage des coordonnées ;
- `skills.py` : normalisation du texte et extraction des compétences ESCO
  (exact, synonyme, forme, approché) ;
- `features.py` : critères d'un couple profil-offre (compétences, expérience,
  diplôme, ville, niveau du poste, contrat), chacun entre 0 et 1 ;
- `matching/semantic.py` : moteur de matching (pertinence puis contexte),
  avec ou sans embeddings ;
- `prediction.py` : `Recommender`, qui enchaîne lecture du CV, extraction des
  compétences et classement des offres (Top k) ;
- `api/` : application FastAPI (routes, schémas, contrôle des fichiers envoyés,
  métriques) ;
- `frontend/` : interface Streamlit et son client HTTP ;
- `persistence/` : enregistrement facultatif des prédictions dans PostgreSQL.

## 5. Technologies

| Domaine | Technologies |
|---|---|
| Langage | Python 3.11 (`pyproject.toml` accepte Python 3.11 et 3.12) |
| API | FastAPI, Uvicorn, Pydantic |
| Interface web | Streamlit |
| Lecture des CV | pdfplumber, python-docx |
| Compétences | référentiel ESCO v1.2.1 (français), rapidfuzz |
| Données et apprentissage | pandas, scikit-learn |
| Embeddings (option) | Sentence Transformers, Qwen3-Embedding-0.6B |
| Base de données (option) | PostgreSQL 16, pgvector |
| Qualité | Pytest, Ruff, Black |

## 6. Installation

### Prérequis

- Python 3.11 (ou 3.12) ;
- Git ;
- Docker, seulement pour l'option PostgreSQL.

### Étapes

```bash
git clone https://github.com/trombatimalak/E-MATCHING-ANAPEC.git
cd E-MATCHING-ANAPEC
```

Créer et activer un environnement virtuel :

```powershell
# Windows (PowerShell)
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
```

```bash
# Linux / macOS
python3.11 -m venv .venv
source .venv/bin/activate
```

Installer le projet avec les outils de développement et l'interface web :

```bash
python -m pip install -e ".[dev,frontend]"
```

### Options

- **Embeddings** (Qwen3, plus précis mais plus lent ; installe PyTorch, plusieurs
  centaines de Mo) :

  ```bash
  python -m pip install -e ".[nlp]"
  ```

  Puis lancer l'API avec `EMATCHING_MODEL=qwen3-0.6b` au lieu de `none`.

- **PostgreSQL** (stockage des prédictions) :

  ```bash
  docker compose -f compose.db.yaml up -d
  ```

  La base écoute sur le port 5433. Pour l'utiliser, définir avant de lancer
  l'API :
  `EMATCHING_DATABASE_URL=postgresql://ematching:ematching_dev@127.0.0.1:5433/ematching`.
  Ces identifiants servent uniquement au développement local. Le schéma et sa
  validation sont décrits dans `docs/database.md`.

## 7. Exécution

### Lancer l'API

`EMATCHING_MODEL=none` lance le mode léger, sans embeddings.

```powershell
# Windows (PowerShell)
$env:EMATCHING_MODEL = "none"
python -m uvicorn ematching.api.app:app
```

```bash
# Linux / macOS
EMATCHING_MODEL=none python -m uvicorn ematching.api.app:app
```

Adresses utiles :

- documentation interactive (Swagger) : <http://127.0.0.1:8000/docs>
- état de l'API : <http://127.0.0.1:8000/health>
- moteur prêt : <http://127.0.0.1:8000/ready>

| Méthode | Route | Rôle |
|---|---|---|
| POST | `/api/v1/matching/predict-file` | Top k depuis un fichier CV PDF ou DOCX (5 Mio maximum) |
| POST | `/api/v1/matching/predict-text` | Top k depuis le texte d'un CV |
| POST | `/api/v1/matching/predict` | Top k depuis un profil structuré (compétences, expérience, diplôme, ville…) |
| GET | `/api/v1/models/info` | Version du moteur, modèle utilisé et disponibilité |

Le détail des requêtes et des réponses est dans `docs/api_contract.md`.

### Lancer l'interface web

Dans un second terminal (environnement virtuel activé) :

```bash
python -m streamlit run src/ematching/frontend/app.py
```

L'interface s'ouvre sur <http://localhost:8501>. Elle appelle l'API sur
`http://127.0.0.1:8000` ; une autre adresse peut être donnée avec la variable
`EMATCHING_API_URL`.

### Tester avec un CV

Des CV fictifs sont fournis dans `data/samples/cv/`. Avec l'API lancée :

```bash
curl -X POST http://127.0.0.1:8000/api/v1/matching/predict-file \
  -F "profile_id=P-CV-003" \
  -F "limit=5" \
  -F "file=@data/samples/cv/cv_03_comptable.pdf;type=application/pdf"
```

Sous Windows PowerShell, écrire `curl.exe` au lieu de `curl`. On peut aussi
envoyer un CV depuis la page `/docs` ou depuis l'interface Streamlit. Le CV
`cv_09_scanne.pdf` est un CV scanné : il est refusé avec le code 422.

### Lancer les tests et les contrôles de qualité

```bash
python -m pytest
python -m ruff check .
python -m black --check .
```

Les tests de l'API utilisent un faux moteur : ils ne téléchargent ni Qwen ni
PyTorch. Les tests PostgreSQL ne s'exécutent que si
`EMATCHING_TEST_DATABASE_URL` est définie.

## 8. Résultats principaux

Mesures sur les données synthétiques du projet (labels provisoires) et sur
100 paires annotées par l'équipe. Ce sont des indices de qualité du prototype,
pas des garanties sur des données réelles.

| Mesure | Résultat | Source |
|---|---|---|
| Classement Top 5 (NDCG@5) sur le jeu de test, mode sans embeddings | **0,656** (90 profils × 48 offres ; P@5 0,229, R@5 0,871, MRR 0,623) | `models/selected_config.json` |
| Classement Top 5 (NDCG@5) sur le test, avec Qwen3 | 0,690 | `reports/qwen3/selected_config.json` |
| Extraction des compétences (F1 sur les CV de contrôle) | de **0,18** (libellés ESCO exacts) à **0,67** (lexique : exact, synonyme, forme, approché ; précision 84 %, rappel 55 %) | `scripts/evaluate_extraction.py` |
| Accord avec 100 annotations humaines (Spearman) | **0,512** avec Qwen3 (sans contexte) ; 0,374 sans embeddings, avec contexte (configuration par défaut) | `docs/mlops.md` |
| Tests automatiques | **179 réussis**, 3 ignorés (MLflow et 2 intégrations PostgreSQL non configurés) | `python -m pytest` |

Le détail des évaluations (validation, comparaison avec Qwen3, intervalles de
confiance) est dans `docs/mlops.md`.

## 9. Structure du dépôt

```text
E-MATCHING-ANAPEC/
├── src/ematching/       code de l'application (moteur, API, interface web)
├── tests/               tests automatiques (Pytest)
├── config/              poids du score, règles de contexte, seuils de validation
├── data/
│   ├── processed/       offres, profils, référentiel de compétences, paires
│   ├── annotations/     annotations humaines (gold_100.csv)
│   ├── lexicon/         synonymes des compétences
│   └── samples/cv/      CV fictifs pour les tests et les démonstrations
├── scripts/             génération des données, évaluations, démonstrations
├── db/                  schéma PostgreSQL et migrations
├── models/              configuration retenue et métriques (référence sans embeddings)
├── reports/             comparaison avec Qwen3 et export des expériences
├── docs/                documentation technique
├── deployment/          démarrage en production et tests de fumée
├── monitoring/          supervision Prometheus et Grafana
├── performance/         tests de charge JMeter
├── compose.db.yaml      PostgreSQL + pgvector pour le développement local
└── pyproject.toml       dépendances et configuration des outils
```

## 10. Équipe

- Safia Tirar
- Imane Barmane
- Malak Trombati
- Soukaina Chennani

## Documentation complémentaire

- [Contrat de l'API](docs/api_contract.md)
- [Interface Streamlit](docs/frontend.md)
- [Fiche des données](docs/data_card.md)
- [Guide d'annotation](docs/annotation_guide.md)
- [Base de données](docs/database.md) et [validation PostgreSQL](docs/database_testing.md)
- [Persistance des prédictions](docs/persistence.md)
- [MLOps et suivi MLflow](docs/mlops.md)
- [Environnement Python reproductible](docs/environment.md)
- [Validation du projet](docs/testing.md)
- [Qualité logicielle et performances](docs/quality_performance.md)
- [Intégration continue](docs/ci.md)
- [Exécution en production](docs/production.md)
- [Déploiement Azure](docs/azure_deployment.md)
- [Supervision Prometheus et Grafana](docs/monitoring.md)
