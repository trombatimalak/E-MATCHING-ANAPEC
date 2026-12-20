"""Métriques Prometheus de l'API : HTTP techniques et métier agrégées.

Aucune métrique ne contient de nom, d'identifiant ni de contenu de CV : le label
`handler` est le gabarit de la route (jamais la valeur d'un identifiant) et les
autres labels viennent de listes ou de formats fixes.
"""

import re
import time

import psutil
from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

METRICS_PATH = "/metrics"
CV_OUTCOMES = {"ok", "refused", "error"}
ENGINE_PATTERN = re.compile(r"[a-z0-9._-]{1,40}")
LATENCY_BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
SCORE_BUCKETS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)

REQUESTS = Counter(
    "http_requests_total", "Requêtes HTTP", ["handler", "method", "status"]
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "Durée des requêtes HTTP",
    ["handler", "method"],
    buckets=LATENCY_BUCKETS,
)
MATCHINGS = Counter(
    "ematching_matchings_total", "Nombre de matchings exécutés", ["engine"]
)
TOP_SCORE = Histogram(
    "ematching_top_score", "Meilleur score de chaque Top 5", buckets=SCORE_BUCKETS
)
CV_PARSED = Counter("ematching_cv_parsed_total", "CV analysés", ["outcome"])
MEMORY = Gauge("ematching_process_memory_bytes", "Mémoire résidente du processus")
MEMORY.set_function(lambda: psutil.Process().memory_info().rss)


def record_matching(engine: str, top_score: float | None = None) -> None:
    """Compte un matching (moteur + meilleur score), sans donnée personnelle."""
    if not ENGINE_PATTERN.fullmatch(engine):
        raise ValueError("Nom de moteur invalide pour une métrique")
    MATCHINGS.labels(engine=engine).inc()
    if top_score is not None:
        TOP_SCORE.observe(min(max(top_score, 0.0), 1.0))


def record_cv(outcome: str) -> None:
    """Compte un CV analysé : ok, refused (scanné, illisible) ou error."""
    if outcome not in CV_OUTCOMES:
        raise ValueError("Résultat d'analyse invalide pour une métrique")
    CV_PARSED.labels(outcome=outcome).inc()


def setup_metrics(app: FastAPI) -> None:
    """Ajoute le middleware de mesure et GET /metrics (peut être appelé par app)."""

    @app.middleware("http")
    async def collect_http_metrics(request: Request, call_next):
        if request.url.path == METRICS_PATH:
            return await call_next(request)
        start = time.perf_counter()
        status = "500"
        try:
            response = await call_next(request)
            status = str(response.status_code)
            return response
        finally:
            route = request.scope.get("route")
            handler = route.path if route is not None else "unmatched"
            REQUESTS.labels(handler, request.method, status).inc()
            LATENCY.labels(handler, request.method).observe(time.perf_counter() - start)

    @app.get(METRICS_PATH, include_in_schema=False)
    def metrics_endpoint() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
