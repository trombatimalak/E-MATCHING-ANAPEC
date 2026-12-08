# Base de données

Schéma : `db/schema.sql` (PostgreSQL 16 + pgvector).

| Table | Rôle |
|---|---|
| `users` | Comptes (e-mail, mot de passe haché, rôle : candidate, recruiter, admin, counselor) |
| `skills`, `skill_synonyms` | Référentiel de compétences ESCO et synonymes |
| `candidate_profiles`, `profile_skills` | Profils et compétences extraites (méthode et texte d'origine conservés) |
| `job_offers`, `offer_skills` | Offres, compétences requises ou souhaitables |
| `profile_embeddings`, `offer_embeddings` | Vecteurs pgvector (1024 dimensions, un par modèle) |
| `match_results` | Score, détail, compétences communes et manquantes par paire et par moteur |
| `evaluation_runs` | Métriques des moteurs (dashboard) |
| `audit_log` | Journal des accès |

## Choix de conception

- Aucune donnée d'identité (nom, âge, genre, photo) : seulement l'e-mail du compte.
- `external_id` conserve les identifiants du dataset (P0001, O0001) pour l'import.
- Supprimer un compte supprime son profil, ses compétences, ses vecteurs et ses résultats (CASCADE).
- La dimension des vecteurs dépend du modèle : changer de modèle impose de
  recréer `profile_embeddings` et `offer_embeddings` avec la nouvelle dimension.

Le choix officiel du projet est Qwen3-0.6B avec des vecteurs de 1024 dimensions.
e5-small reste une solution de secours pour les machines limitées, mais son usage
avec des vecteurs de 384 dimensions exigerait une migration ou des tables séparées.

## Validation locale

La validation utilise uniquement PostgreSQL et pgvector dans Docker :

```bash
sh scripts/check_database.sh
```

Le script applique le schéma deux fois, vérifie les tables, clés étrangères,
contraintes, index HNSW et dimensions, puis redémarre PostgreSQL pour contrôler
la persistance. Le conteneur et son volume restent disponibles après le test.

Arrêt sans suppression des données :

```bash
docker compose -f compose.db.yaml stop
```

La suppression du volume avec `down -v` efface les données de test et doit rester
une action explicite.
