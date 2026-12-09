"""Exceptions et réponses d'erreur propres à l'API."""

from fastapi import Request
from fastapi.responses import JSONResponse


class EngineUnavailableError(RuntimeError):
    """Le moteur n'a pas pu être chargé ou n'est pas prêt."""


class PredictionError(RuntimeError):
    """Le moteur est chargé mais le calcul de recommandation a échoué."""


class PersistenceUnavailableError(RuntimeError):
    """La persistance configurée n'est pas disponible."""


class CVUploadError(ValueError):
    """Le fichier CV transmis ne satisfait pas le contrat HTTP."""

    def __init__(self, message: str, status_code: int):
        super().__init__(message)
        self.status_code = status_code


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


async def cv_upload_error_handler(
    request: Request, error: CVUploadError
) -> JSONResponse:
    """Retourne le statut précis de validation du fichier multipart."""
    return JSONResponse(status_code=error.status_code, content={"detail": str(error)})
