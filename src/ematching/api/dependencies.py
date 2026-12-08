"""Dépendances injectées dans les routes FastAPI."""

from fastapi import Request

from ematching.api.exceptions import (
    EngineUnavailableError,
    PersistenceUnavailableError,
)
from ematching.persistence.base import PredictionRepository
from ematching.prediction import Recommender


def get_recommender(request: Request) -> Recommender:
    """Retourne l'unique moteur chargé au démarrage de l'application."""
    recommender = getattr(request.app.state, "recommender", None)
    if recommender is None:
        raise EngineUnavailableError("Le moteur de recommandation est indisponible.")
    return recommender


def get_repository(request: Request) -> PredictionRepository | None:
    """Retourne la persistance configurée, ou None en mode local éphémère."""
    repository = getattr(request.app.state, "repository", None)
    required = getattr(request.app.state, "repository_required", False)
    if required and repository is None:
        raise PersistenceUnavailableError("La persistance est indisponible.")
    return repository
