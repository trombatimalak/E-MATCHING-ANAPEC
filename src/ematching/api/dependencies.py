"""Dépendances injectées dans les routes FastAPI."""

from fastapi import Request

from ematching.api.exceptions import EngineUnavailableError
from ematching.prediction import Recommender


def get_recommender(request: Request) -> Recommender:
    """Retourne l'unique moteur chargé au démarrage de l'application."""
    recommender = getattr(request.app.state, "recommender", None)
    if recommender is None:
        raise EngineUnavailableError("Le moteur de recommandation est indisponible.")
    return recommender
