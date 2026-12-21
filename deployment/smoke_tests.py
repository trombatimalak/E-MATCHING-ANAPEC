#!/usr/bin/env python3
"""Smoke tests HTTP de l'API E-Matching déployée."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Mapping
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
PROFILE_ID = "SMOKE-SYNTHETIC-001"
PREDICTION_PAYLOAD = {
    "profile": {
        "profile_id": PROFILE_ID,
        "skills": ["techniques comptables", "principes budgétaires"],
        "years_experience": 3,
        "education_level": "Bac+3",
        "city": "Fès",
        "languages": ["Français", "Arabe"],
        "contract_preference": ["CDI"],
    },
    "limit": 3,
}


class SmokeTestError(RuntimeError):
    """Erreur attendue et lisible d'un contrôle HTTP."""


def _url(base_url: str, path: str) -> str:
    return urljoin(f"{base_url.rstrip('/')}/", path.lstrip("/"))


def _request(
    base_url: str,
    path: str,
    timeout: float,
    payload: Mapping[str, Any] | None = None,
) -> tuple[int, bytes, str]:
    data = None
    headers = {"Accept": "application/json"}
    method = "GET"
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
        method = "POST"
    request = Request(_url(base_url, path), data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.status, response.read(), response.headers.get_content_type()
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise SmokeTestError(f"{method} {path}: HTTP {error.code}: {detail}") from error
    except (TimeoutError, URLError, OSError) as error:
        raise SmokeTestError(f"{method} {path}: API inaccessible: {error}") from error


def _json_response(
    base_url: str,
    path: str,
    timeout: float,
    payload: Mapping[str, Any] | None = None,
) -> Any:
    status, body, _ = _request(base_url, path, timeout, payload)
    if status != 200:
        raise SmokeTestError(f"{path}: statut attendu 200, reçu {status}")
    try:
        return json.loads(body)
    except json.JSONDecodeError as error:
        raise SmokeTestError(f"{path}: réponse JSON invalide") from error


def _wait_until_available(base_url: str, request_timeout: float, wait_timeout: float):
    deadline = time.monotonic() + wait_timeout
    last_error: SmokeTestError | None = None
    while True:
        try:
            body = _json_response(base_url, "/health", request_timeout)
            if body != {"status": "ok"}:
                raise SmokeTestError(f"/health: réponse inattendue: {body!r}")
            return
        except SmokeTestError as error:
            last_error = error
        if time.monotonic() >= deadline:
            raise SmokeTestError(
                f"API indisponible après {wait_timeout:g} s: {last_error}"
            ) from last_error
        time.sleep(min(0.5, max(0.0, deadline - time.monotonic())))


def _validate_recommendations(body: Any) -> None:
    if not isinstance(body, dict):
        raise SmokeTestError("predict: la réponse doit être un objet JSON")
    if body.get("profile_id") != PROFILE_ID:
        raise SmokeTestError("predict: profile_id absent ou incorrect")
    if not isinstance(body.get("engine_version"), str):
        raise SmokeTestError("predict: engine_version absent ou incorrect")

    recommendations = body.get("recommendations")
    if not isinstance(recommendations, list) or not recommendations:
        raise SmokeTestError("predict: aucune recommandation valide")
    if len(recommendations) > PREDICTION_PAYLOAD["limit"]:
        raise SmokeTestError("predict: trop de recommandations")

    previous_score = float("inf")
    for expected_rank, recommendation in enumerate(recommendations, start=1):
        if not isinstance(recommendation, dict):
            raise SmokeTestError("predict: recommandation non structurée")
        if recommendation.get("rank") != expected_rank:
            raise SmokeTestError("predict: rangs non consécutifs")
        if not isinstance(recommendation.get("offer_id"), str):
            raise SmokeTestError("predict: offer_id absent ou incorrect")
        score = recommendation.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise SmokeTestError("predict: score non numérique")
        if not 0 <= score <= 1:
            raise SmokeTestError("predict: score hors de l'intervalle [0, 1]")
        if score > previous_score:
            raise SmokeTestError("predict: recommandations non triées par score")
        previous_score = score
        if not isinstance(recommendation.get("parts"), dict):
            raise SmokeTestError("predict: décomposition du score absente")
        for field in ("common_skills", "missing_skills"):
            if not isinstance(recommendation.get(field), list):
                raise SmokeTestError(f"predict: {field} absent ou incorrect")


def _validate_model_info(body: Any) -> None:
    if not isinstance(body, dict):
        raise SmokeTestError("models/info: la réponse doit être un objet JSON")
    if not isinstance(body.get("engine_version"), str) or not body["engine_version"]:
        raise SmokeTestError("models/info: engine_version absent ou incorrect")
    if not isinstance(body.get("model"), str) or not body["model"]:
        raise SmokeTestError("models/info: modèle absent ou incorrect")
    if not isinstance(body.get("embeddings_enabled"), bool):
        raise SmokeTestError("models/info: embeddings_enabled absent ou incorrect")
    if body.get("available") is not True:
        raise SmokeTestError("models/info: moteur indisponible")


def _validate_openapi(body: Any) -> None:
    if not isinstance(body, dict) or not isinstance(body.get("openapi"), str):
        raise SmokeTestError("openapi.json: document OpenAPI invalide")
    paths = body.get("paths")
    if not isinstance(paths, dict) or "/api/v1/matching/predict" not in paths:
        raise SmokeTestError("openapi.json: route predict absente")


def _validate_metrics(body: bytes, content_type: str) -> None:
    if content_type != "text/plain":
        raise SmokeTestError("metrics: type de contenu Prometheus invalide")
    text = body.decode("utf-8", errors="replace")
    required = (
        "http_requests_total",
        "ematching_matchings_total",
        "ematching_process_memory_bytes",
    )
    missing = [metric for metric in required if metric not in text]
    if missing:
        raise SmokeTestError(f"metrics: séries Prometheus absentes: {missing}")
    if PROFILE_ID in text:
        raise SmokeTestError("metrics: identifiant de profil synthétique exposé")


def run_smoke_tests(base_url: str, request_timeout: float, wait_timeout: float):
    _wait_until_available(base_url, request_timeout, wait_timeout)
    print("PASS GET /health")

    ready = _json_response(base_url, "/ready", request_timeout)
    if ready != {"status": "ready"}:
        raise SmokeTestError(f"/ready: réponse inattendue: {ready!r}")
    print("PASS GET /ready")

    status, body, content_type = _request(base_url, "/docs", request_timeout)
    if status != 200 or not body or content_type != "text/html":
        raise SmokeTestError("/docs: documentation HTML indisponible")
    print("PASS GET /docs")

    openapi = _json_response(base_url, "/openapi.json", request_timeout)
    _validate_openapi(openapi)
    print("PASS GET /openapi.json")

    model_info = _json_response(base_url, "/api/v1/models/info", request_timeout)
    _validate_model_info(model_info)
    print("PASS GET /api/v1/models/info")

    prediction = _json_response(
        base_url,
        "/api/v1/matching/predict",
        request_timeout,
        PREDICTION_PAYLOAD,
    )
    _validate_recommendations(prediction)
    print(
        "PASS POST /api/v1/matching/predict "
        f"({len(prediction['recommendations'])} recommandations)"
    )

    status, metrics, content_type = _request(base_url, "/metrics", request_timeout)
    if status != 200:
        raise SmokeTestError(f"/metrics: statut attendu 200, reçu {status}")
    _validate_metrics(metrics, content_type)
    print("PASS GET /metrics")


def _positive_float(value: str) -> float:
    parsed = float(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("la valeur doit être strictement positive")
    return parsed


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default=os.getenv("EMATCHING_API_URL", DEFAULT_BASE_URL),
        help="URL de base (défaut: EMATCHING_API_URL ou %(default)s)",
    )
    parser.add_argument(
        "--request-timeout",
        type=_positive_float,
        default=5.0,
        help="délai maximal de chaque requête, en secondes",
    )
    parser.add_argument(
        "--wait-timeout",
        type=_positive_float,
        default=30.0,
        help="délai maximal d'attente du démarrage, en secondes",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        run_smoke_tests(args.base_url, args.request_timeout, args.wait_timeout)
    except SmokeTestError as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    print(f"Tous les smoke tests ont réussi sur {args.base_url.rstrip('/')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
