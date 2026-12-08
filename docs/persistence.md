# Persistance backend v1

La persistance est une dépendance optionnelle de l'API. Le moteur de matching ne
connaît ni psycopg, ni FastAPI, ni PostgreSQL.

## Configuration

```bash
export EMATCHING_DATABASE_URL='postgresql://ematching:ematching_dev@127.0.0.1:5433/ematching'
EMATCHING_MODEL=none uvicorn ematching.api.app:app
```

Sans `EMATCHING_DATABASE_URL`, les prédictions restent éphémères et le contrat
HTTP existant est préservé. Lorsqu'une URL est fournie, la connexion est ouverte
au démarrage et fermée pendant l'arrêt FastAPI.

## Transaction de prédiction

`PredictionRepository.save_prediction(...)` effectue dans une transaction :

1. l'upsert du profil par `external_id` ;
2. l'upsert des offres recommandées ;
3. le remplacement des anciens résultats du même profil et moteur ;
4. l'insertion du score, de ses parties et des compétences communes/manquantes.

Une erreur annule toute la transaction. L'API retourne alors `503` sans exposer
les détails internes de PostgreSQL.

## Relecture

Le repository permet de relire :

- un profil et ses listes de compétences/langues ;
- une offre et ses compétences requises/souhaitables ;
- les `MatchResult` triés par score décroissant.

Les tableaux bruts conservent les entrées du moteur. Les tables `profile_skills`
et `offer_skills` restent réservées aux liens normalisés avec le référentiel ESCO.

## Migration

`db/migrations/001_persistence_payload.sql` rend l'expérience candidat nullable
et décimale, puis ajoute les tableaux de compétences brutes. La migration est
réexécutable et fait partie de `scripts/check_database.sh`.

## Tests

```bash
sh scripts/check_database.sh
EMATCHING_TEST_DATABASE_URL='postgresql://ematching:ematching_dev@127.0.0.1:5433/ematching' \
  pytest -q tests/test_persistence_postgres.py
```

Sans `EMATCHING_TEST_DATABASE_URL`, le test d'intégration est explicitement ignoré
et les tests unitaires n'ouvrent aucune connexion externe.

## Limites actuelles

- Une connexion psycopg est conservée par processus FastAPI ; aucun pool n'est
  ajouté dans cette première tranche.
- Aucun endpoint de consultation de l'historique n'est encore exposé.
- Aucun fichier CV, mot de passe utilisateur ou embedding n'est enregistré par
  cette tranche.
- Les identifiants et mots de passe Compose sont exclusivement locaux.
