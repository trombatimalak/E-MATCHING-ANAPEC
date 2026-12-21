
# Qualité logicielle et performances — E-Matching ANAPEC

## 1. Environnement

- Branche : `feature/quality-performance`
- Python : 3.12.10
- JMeter : 5.6.3
- API testée : FastAPI, moteur `rule-semantic-v2`
- Environnement : localhost, sans Qwen3
- Date des mesures : 16 décembre 2026

## 2. Qualité logicielle

### Résultats des tests

| Indicateur | Résultat |
|---|---|
| Tests réussis | 145 |
| Tests ignorés | 2 (PostgreSQL) |
| Tests échoués | 0 |
| Couverture globale | 81 % |
| Couverture preprocessing.py | 97 % |
| Couverture initiale globale | 78 % |

Les tests ajoutés couvrent le nettoyage des compétences, la détection des anomalies et la validation des résultats JMeter.

### Zones insuffisamment couvertes

- PostgreSQL : 28 %
- Frontend Streamlit app.py : 40 %
- Frontend Streamlit components.py : 40 %
- Embeddings : 46 %

Les tests PostgreSQL nécessitent une base de test configurée. Les tests du frontend doivent être isolés de l'état réel du serveur FastAPI.

### Rapports

- `coverage.xml` : couverture au format XML.
- `pytest-report.xml` : résultats des tests au format JUnit.
- Les rapports sont générés localement et exclus de Git.

## 3. SonarQube

Configuration : `sonar-project.properties`.

Quality Gate à configurer sur le serveur :

- Couverture du nouveau code >= 80 %.
- Aucun nouveau bug.
- Aucune nouvelle vulnérabilité.
- Duplication du nouveau code <= 3 %.

Le workflow CI récupère `coverage.xml` et `pytest-report.xml`, exécute l'action
officielle SonarQube avec l'historique Git complet et attend le Quality Gate.
Une analyse rouge, inaccessible ou expirée bloque le packaging Azure.

Configuration manuelle requise :

- variable GitHub `SONAR_HOST_URL` avec une URL HTTPS accessible publiquement ;
- secret GitHub `SONAR_TOKEN` ;
- projet SonarQube `e-matching-anapec` ;
- Quality Gate sur le nouveau code : couverture ≥ 80 %, bugs = 0,
  vulnérabilités = 0, duplication ≤ 3 % ;
- définition de la période de nouveau code et, si disponible dans l'édition du
  serveur, intégration GitHub pour la décoration des pull requests.

Le run CI #9 de la PR #13 a exécuté cette analyse sur le commit `5bc423d` et la
Quality Gate SonarCloud a répondu `PASSED`. Cette preuve concerne la branche
SonarCloud basée sur `35c42ff`. Ses changements sont intégrés localement ; le
commit consolidé avec monitoring doit encore obtenir son propre verdict.

## 4. Tests de performance JMeter

### Configuration

- Endpoint : POST /api/v1/matching/predict
- Serveur : 127.0.0.1:8000
- 20 utilisateurs virtuels
- Ramp-up : 5 secondes
- 10 itérations par utilisateur
- 200 requêtes prévues
- Données synthétiques

### Résultats réels

| Indicateur | Résultat |
|---|---|
| Requêtes exécutées | 200 |
| Erreurs | 0 |
| Taux d'erreur | 0,00 % |
| Temps moyen | 5,84 ms |
| P95 | 9 ms |
| Débit JMeter | 41,3 requêtes/s |
| Validation | PASS |

Ces résultats concernent uniquement le moteur léger sans embeddings Qwen3, sur une instance locale. Ils ne constituent pas une mesure de performance en production.

## 5. Vérification automatique

Script : `performance/check_results.py`.

Seuils :
- Taux d'erreur <= 1 %.
- P95 <= 500 ms.

Codes de sortie :
- 0 : validation réussie.
- 1 : seuil dépassé.
- 2 : fichier JTL invalide ou inaccessible.

### Expérimentations négatives

| Scénario | Résultat |
|---|---|
| P95 de 800 ms | FAIL, code 1 |
| Taux d'erreur de 33,33 % | FAIL, code 1 |

Les scénarios ont été simulés avec des fichiers JTL synthétiques, sans générer de charge supplémentaire.

## 6. Commandes pour la CI/CD

### Quality

```powershell
python -m ruff check .
python -m black --check .
```

### Tests

```powershell
python -m pytest -q --cov=ematching --cov-report=xml:coverage.xml --junitxml=pytest-report.xml
```

### SonarQube

```powershell
sonar-scanner
```

Le serveur SonarQube, son jeton d'authentification et le Quality Gate doivent être configurés dans l'environnement CI/CD.

### Performance

```powershell
jmeter -n -t performance/test.jmx -l performance/results/results.jtl -e -o performance/results/html
python performance/check_results.py performance/results/results.jtl
```

La commande JMeter doit être lancée uniquement contre une instance locale de test ou un environnement explicitement autorisé.

## 7. Limites et améliorations futures

- Mesurer les performances avec Qwen3 dans un environnement adapté.
- Tester PostgreSQL avec une base dédiée.
- Ajouter des tests frontend indépendants de la disponibilité réelle de l'API.
- Exécuter et vérifier le Quality Gate sur SonarQube.
- Conserver les rapports JTL/HTML et XML/JUnit comme artefacts CI/CD.
