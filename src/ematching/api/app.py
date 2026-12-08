"""Application FastAPI, sans logique de matching dupliquée."""

import os
from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request

from ematching.api.dependencies import get_recommender
from ematching.api.exceptions import (
    EngineUnavailableError,
    PredictionError,
    engine_unavailable_handler,
    prediction_error_handler,
)
from ematching.api.schemas import (
    HealthResponse,
    ModelInfoResponse,
    PredictionRequest,
    PredictionResponse,
    RecommendationOutput,
)
from ematching.prediction import Recommender

ENGINE_VERSION = "rule-semantic-v1"
MODEL_ENV = "EMATCHING_MODEL"


def _optional_text(value) -> str | None:
    return value if isinstance(value, str) else None


def create_app(
    recommender_factory: Callable[[], Recommender] | None = None,
    model: str | None = None,
) -> FastAPI:
    """Construit l'application ; la factory permet des tests sans modèle lourd."""
    configured_model = model or os.getenv(MODEL_ENV, "none")
    factory = recommender_factory or (
        lambda: Recommender(
            model=None if configured_model.lower() == "none" else configured_model
        )
    )

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        try:
            application.state.recommender = factory()
        except Exception as error:  # le processus reste vivant pour /health
            application.state.recommender = None
            application.state.engine_error = error
        yield
        application.state.recommender = None

    application = FastAPI(
        title="E-Matching ANAPEC API",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.add_exception_handler(
        EngineUnavailableError, engine_unavailable_handler
    )
    application.add_exception_handler(PredictionError, prediction_error_handler)

    @application.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @application.get("/ready", response_model=HealthResponse)
    def ready(
        recommender: Recommender = Depends(get_recommender),
    ) -> HealthResponse:
        del recommender
        return HealthResponse(status="ready")

    @application.get("/api/v1/models/info", response_model=ModelInfoResponse)
    def model_info(request: Request) -> ModelInfoResponse:
        return ModelInfoResponse(
            engine_version=ENGINE_VERSION,
            model=configured_model,
            embeddings_enabled=configured_model.lower() != "none",
            available=getattr(request.app.state, "recommender", None) is not None,
        )

    @application.post("/api/v1/matching/predict", response_model=PredictionResponse)
    def predict(
        payload: PredictionRequest,
        recommender: Recommender = Depends(get_recommender),
    ) -> PredictionResponse:
        try:
            recommendation = recommender.recommend_profile(
                payload.profile.to_engine_profile(), k=payload.limit
            )
        except Exception as error:
            raise PredictionError(
                "Le moteur n'a pas pu calculer les recommandations."
            ) from error
        items = []
        for rank, (result, offer) in enumerate(
            zip(recommendation.results, recommendation.offers), start=1
        ):
            items.append(
                RecommendationOutput(
                    rank=rank,
                    offer_id=result.offer_id,
                    title=_optional_text(offer.get("title")),
                    city=_optional_text(offer.get("city")),
                    contract_type=_optional_text(offer.get("contract_type")),
                    score=result.score,
                    parts=result.parts,
                    common_skills=result.common_skills,
                    missing_skills=result.missing_skills,
                )
            )
        return PredictionResponse(
            engine_version=ENGINE_VERSION,
            profile_id=payload.profile.profile_id,
            recommendations=items,
            warnings=recommendation.warnings,
        )

    return application


app = create_app()
