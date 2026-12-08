"""Exceptions et réponses d'erreur propres à l'API."""

from fastapi import Request
from fastapi.responses import JSONResponse


class EngineUnavailableError(RuntimeError):
    """Le moteur n'a pas pu être chargé ou n'est pas prêt."""


class PredictionError(RuntimeError):
    """Le moteur est chargé mais le calcul de recommandation a échoué."""


class PersistenceUnavailableError(RuntimeError):
    """La persistance configurée n'est pas disponible."""


async def engine_unavailable_handler(
    request: Request, error: EngineUnavailableError
) -> JSONResponse:
    """Traduit une indisponibilité du moteur en réponse HTTP 503."""
    return JSONResponse(status_code=503, content={"detail": str(error)})


async def prediction_error_handler(
    request: Request, error: PredictionError
) -> JSONResponse:
    """Retourne un message stable sans exposer les détails internes."""
    return JSONResponse(status_code=500, content={"detail": str(error)})


async def persistence_unavailable_handler(
    request: Request, error: PersistenceUnavailableError
) -> JSONResponse:
    """Traduit une indisponibilité PostgreSQL en réponse HTTP 503."""
    return JSONResponse(status_code=503, content={"detail": str(error)})
