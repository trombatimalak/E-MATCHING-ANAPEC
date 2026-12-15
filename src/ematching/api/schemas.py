"""Contrats Pydantic de l'API v1."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_CV_TEXT_LENGTH = 50_000


class StrictModel(BaseModel):
    """Base commune : les champs non documentés sont rejetés."""

    model_config = ConfigDict(extra="forbid")


class ProfileInput(StrictModel):
    """Profil saisi avec des listes conviviales côté HTTP."""

    profile_id: Annotated[str, Field(min_length=1)]
    skills: list[str] = Field(default_factory=list)
    years_experience: Annotated[float | None, Field(ge=0)] = None
    education_level: str | None = None
    city: str | None = None
    languages: list[str] = Field(default_factory=list)
    contract_preference: list[str] = Field(default_factory=list)

    def to_engine_profile(self) -> dict:
        """Adapte les listes au format séparé par `|` attendu par le moteur."""
        profile = self.model_dump()
        profile["skills"] = "|".join(self.skills)
        profile["languages"] = "|".join(self.languages)
        profile["contract_preference"] = "|".join(self.contract_preference)
        return profile


class PredictionRequest(StrictModel):
    profile: ProfileInput
    limit: Annotated[int, Field(ge=1, le=50)] = 5


class TextPredictionRequest(StrictModel):
    profile_id: Annotated[str, Field(min_length=1)]
    text: Annotated[str, Field(min_length=1, max_length=MAX_CV_TEXT_LENGTH)]
    limit: Annotated[int, Field(ge=1, le=50)] = 5

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Le texte du CV ne peut pas être vide.")
        return value


class RecommendationOutput(StrictModel):
    rank: int
    offer_id: str
    title: str | None = None
    city: str | None = None
    contract_type: str | None = None
    score: Annotated[float, Field(ge=0, le=1)]
    relevance: Annotated[float | None, Field(ge=0, le=1)] = None
    context: Annotated[float | None, Field(ge=0, le=1)] = None
    parts: dict[str, float]
    common_skills: list[str]
    missing_skills: list[str]


class PredictionResponse(StrictModel):
    engine_version: str
    profile_id: str
    recommendations: list[RecommendationOutput]
    warnings: list[str]


class HealthResponse(StrictModel):
    status: str


class ModelInfoResponse(StrictModel):
    engine_version: str
    model: str
    embeddings_enabled: bool
    available: bool
