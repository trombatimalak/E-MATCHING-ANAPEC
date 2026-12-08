"""Abstractions et implémentation PostgreSQL de la persistance."""

from ematching.persistence.base import PersistenceError, PredictionRepository
from ematching.persistence.postgres import PostgresPredictionRepository

__all__ = [
    "PersistenceError",
    "PostgresPredictionRepository",
    "PredictionRepository",
]
