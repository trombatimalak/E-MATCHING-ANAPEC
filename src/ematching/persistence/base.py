"""Contrat de persistance indépendant de FastAPI et de PostgreSQL."""

from typing import Protocol

from ematching.matching.base import MatchResult


class PersistenceError(RuntimeError):
    """Une opération de persistance n'a pas pu aboutir."""


class PredictionRepository(Protocol):
    """Stocke et relit l'agrégat profil, offres et résultats de matching."""

    def save_prediction(
        self,
        profile: dict,
        offers: list[dict],
        results: list[MatchResult],
        engine: str,
    ) -> None:
        """Enregistre atomiquement une prédiction complète."""

    def get_profile(self, profile_id: str) -> dict | None:
        """Relit un profil par son identifiant externe."""

    def get_offer(self, offer_id: str) -> dict | None:
        """Relit une offre par son identifiant externe."""

    def list_results(self, profile_id: str, engine: str) -> list[MatchResult]:
        """Relit les résultats du meilleur score au plus faible."""

    def close(self) -> None:
        """Libère les ressources du repository."""
