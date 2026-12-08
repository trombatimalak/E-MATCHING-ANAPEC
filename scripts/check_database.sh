#!/bin/sh

set -eu

COMPOSE_FILE="${COMPOSE_FILE:-compose.db.yaml}"

compose() {
    docker compose -f "$COMPOSE_FILE" "$@"
}

psql_file() {
    compose exec -T postgres psql \
        -v ON_ERROR_STOP=1 \
        -U ematching \
        -d ematching < "$1"
}

compose up -d --wait

echo "1/6 Application du schéma"
psql_file db/schema.sql

echo "2/6 Application de la migration de persistance"
psql_file db/migrations/001_persistence_payload.sql

echo "3/6 Réapplication idempotente du schéma et de la migration"
psql_file db/schema.sql
psql_file db/migrations/001_persistence_payload.sql

echo "4/6 Contrôle de l'extension, des tables, contraintes, index et vecteurs"
psql_file db/check_schema.sql

echo "5/6 Création du marqueur de persistance et redémarrage"
compose exec -T postgres psql \
    -v ON_ERROR_STOP=1 \
    -U ematching \
    -d ematching \
    -c "INSERT INTO candidate_profiles (external_id) VALUES ('DB-PERSISTENCE') ON CONFLICT (external_id) DO NOTHING;"
compose restart postgres
compose up -d --wait

echo "6/6 Contrôle de la persistance"
persisted="$(
    compose exec -T postgres psql \
        -v ON_ERROR_STOP=1 \
        -U ematching \
        -d ematching \
        -tAc "SELECT count(*) FROM candidate_profiles WHERE external_id = 'DB-PERSISTENCE';"
)"
test "$persisted" = "1"

echo "Base validée : schéma, contraintes, HNSW, vecteurs 1024 et persistance OK"
