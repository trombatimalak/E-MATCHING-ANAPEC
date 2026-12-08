# Validation PostgreSQL et pgvector

## Environnement

- Date : 8 décembre 2026
- Branche de travail : `feature/db-schema-validation`
- Commit de base : `42e6c43`
- Schéma examiné : `origin/feature/db-schema`, commit `99ec9a2`
- Image : `pgvector/pgvector:pg16`
- PostgreSQL : `16.16`
- pgvector : `1.0.0`

## Problème reproduit sur le schéma d'origine

La première application de `db/schema.sql` réussissait. Une seconde application
avec `ON_ERROR_STOP=1` quittait avec le code 3 sur l'erreur suivante :

```text
ERROR: relation "users" already exists
```

Le schéma a donc été rendu transactionnel et réexécutable avec `BEGIN`/`COMMIT`,
`CREATE TABLE IF NOT EXISTS` et `CREATE INDEX IF NOT EXISTS`.

## Commandes exécutées

Validation normale :

```bash
sh scripts/check_database.sh
```

Validation indépendante sur un volume neuf et le port 5434 :

```bash
COMPOSE_PROJECT_NAME=ematching-db-fresh \
EMATCHING_DB_PORT=5434 \
sh scripts/check_database.sh
```

## Résultats observés

- Extension `vector` créée et disponible.
- 12 tables attendues créées.
- 12 relations de clé étrangère et leurs actions de suppression vérifiées.
- Contraintes de rôle, expérience, type de contrat et score vérifiées par des
  insertions invalides volontairement rejetées.
- 2 index HNSW utilisant `vector_cosine_ops` trouvés.
- Vecteurs de 1024 dimensions insérés dans les tables profil et offre.
- Vecteur de 3 dimensions rejeté avec le message attendu pour une colonne
  `vector(1024)`.
- Deux applications successives du schéma réussies.
- Marqueur `DB-PERSISTENCE` toujours présent après redémarrage du conteneur.
- Résultat final du script :

```text
Base validée : schéma, contraintes, HNSW, vecteurs 1024 et persistance OK
```

## Limites et choix du modèle

- Les profils, offres et vecteurs `DB-*` sont des données temporaires créées
  uniquement par le contrôle local.
- Le mot de passe du fichier Compose est réservé au conteneur de développement
  local et ne doit pas être utilisé en production.
- Cette validation ne connecte pas FastAPI à PostgreSQL et ne constitue pas une
  migration de production.
- Les clauses `IF NOT EXISTS` rendent l'initialisation locale réexécutable, mais
  ne remplacent pas un outil de migration pour faire évoluer une table existante.
- Le choix officiel est Qwen3-0.6B avec des vecteurs de 1024 dimensions.
- e5-small 384 reste une solution de secours, mais ne doit pas partager les
  colonnes `vector(1024)` : son adoption demanderait une migration ou des tables
  d'embeddings séparées.
