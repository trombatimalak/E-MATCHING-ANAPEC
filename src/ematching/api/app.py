"""Application FastAPI, sans logique de matching dupliquée."""

import os
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from ematching.api.metrics import record_cv, record_matching, setup_metrics

from ematching.api.dependencies import get_recommender, get_repository
from ematching.api.exceptions import (
    CVUploadError,
    EngineUnavailableError,
    PersistenceUnavailableError,
    PredictionError,
    cv_upload_error_handler,
    engine_unavailable_handler,
    persistence_unavailable_handler,
    prediction_error_handler,
)
from ematching.api.schemas import (
    HealthResponse,
    ModelInfoResponse,
    PredictionRequest,
    PredictionResponse,
    RecommendationOutput,
    TextPredictionRequest,
)
from ematching.api.uploads import temporary_cv
from ematching.cv_parser import UnsupportedCVError
from ematching.persistence.base import PredictionRepository
from ematching.persistence.postgres import PostgresPredictionRepository
from ematching.prediction import Recommendation, Recommender

ENGINE_VERSION = "rule-semantic-v2"
MODEL_ENV = "EMATCHING_MODEL"
DATABASE_URL_ENV = "EMATCHING_DATABASE_URL"


def _optional_text(value) -> str | None:
    return value if isinstance(value, str) else None


def _save_prediction(
    repository: PredictionRepository | None,
    recommendation: Recommendation,
) -> None:
    if repository is None:
        return
    try:
        repository.save_prediction(
            recommendation.profile,
            recommendation.offers,
            recommendation.results,
            ENGINE_VERSION,
        )
    except Exception as error:
        raise PersistenceUnavailableError(
            "La prédiction a été calculée mais n'a pas pu être enregistrée."
        ) from error


def _to_response(
    profile_id: str,
    recommendation: Recommendation,
) -> PredictionResponse:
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
                relevance=result.relevance,
                context=result.context,
                parts=result.parts,
                common_skills=result.common_skills,
                missing_skills=result.missing_skills,
            )
        )
    return PredictionResponse(
        engine_version=ENGINE_VERSION,
        profile_id=profile_id,
        recommendations=items,
        warnings=recommendation.warnings,
    )


def create_app(
    recommender_factory: Callable[[], Recommender] | None = None,
    repository_factory: Callable[[], PredictionRepository] | None = None,
    model: str | None = None,
    database_url: str | None = None,
) -> FastAPI:
    """Construit l'application ; la factory permet des tests sans modèle lourd."""
    configured_model = model or os.getenv(MODEL_ENV, "none")
    factory = recommender_factory or (
        lambda: Recommender(
            model=None if configured_model.lower() == "none" else configured_model
        )
    )
    configured_database_url = database_url or os.getenv(DATABASE_URL_ENV)
    repository_required = bool(repository_factory or configured_database_url)
    if repository_factory is not None:
        persistence_factory = repository_factory
    elif configured_database_url:

        def persistence_factory():
            return PostgresPredictionRepository.from_url(configured_database_url)

    else:
        persistence_factory = None

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        try:
            application.state.recommender = factory()
        except Exception as error:  # le processus reste vivant pour /health
            application.state.recommender = None
            application.state.engine_error = error
        application.state.repository_required = repository_required
        application.state.repository = None
        if persistence_factory is not None:
            try:
                application.state.repository = persistence_factory()
            except Exception as error:  # /health reste disponible pour diagnostiquer
                application.state.persistence_error = error
        try:
            yield
        finally:
            repository = application.state.repository
            if repository is not None:
                repository.close()
            application.state.repository = None
            application.state.recommender = None

    application = FastAPI(
        title="E-Matching ANAPEC API",
        version="1.0.0",
        lifespan=lifespan,
    )
    setup_metrics(application)
    application.add_exception_handler(
        EngineUnavailableError, engine_unavailable_handler
    )
    application.add_exception_handler(PredictionError, prediction_error_handler)
    application.add_exception_handler(
        PersistenceUnavailableError, persistence_unavailable_handler
    )
    application.add_exception_handler(CVUploadError, cv_upload_error_handler)

    @application.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @application.get("/ready", response_model=HealthResponse)
    def ready(
        recommender: Recommender = Depends(get_recommender),
        repository: PredictionRepository | None = Depends(get_repository),
    ) -> HealthResponse:
        del recommender, repository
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
        repository: PredictionRepository | None = Depends(get_repository),
    ) -> PredictionResponse:
        try:
            recommendation = recommender.recommend_profile(
                payload.profile.to_engine_profile(), k=payload.limit
            )
        except Exception as error:
            raise PredictionError(
                "Le moteur n'a pas pu calculer les recommandations."
            ) from error
        _save_prediction(repository, recommendation)
        response = _to_response(payload.profile.profile_id, recommendation)
        top_score = (
            response.recommendations[0].score if response.recommendations else None
        )
        record_matching(ENGINE_VERSION, top_score)
        return response

    @application.post(
        "/api/v1/matching/predict-text",
        response_model=PredictionResponse,
    )
    def predict_text(
        payload: TextPredictionRequest,
        recommender: Recommender = Depends(get_recommender),
        repository: PredictionRepository | None = Depends(get_repository),
    ) -> PredictionResponse:
        try:
            recommendation = recommender.recommend_text(
                payload.text,
                k=payload.limit,
            )
        except Exception as error:
            raise PredictionError(
                "Le moteur n'a pas pu analyser le texte du CV."
            ) from error
        recommendation.profile["profile_id"] = payload.profile_id
        _save_prediction(repository, recommendation)
        response = _to_response(payload.profile_id, recommendation)
        top_score = (
            response.recommendations[0].score if response.recommendations else None
        )
        record_matching(ENGINE_VERSION, top_score)
        record_cv("ok")
        return response

    @application.post(
        "/api/v1/matching/predict-file",
        response_model=PredictionResponse,
    )
    def predict_file(
        profile_id: Annotated[str, Form(min_length=1)],
        file: Annotated[UploadFile, File()],
        limit: Annotated[int, Form(ge=1, le=50)] = 5,
        recommender: Recommender = Depends(get_recommender),
        repository: PredictionRepository | None = Depends(get_repository),
    ) -> PredictionResponse:
        profile_id = profile_id.strip()
        if not profile_id:
            raise CVUploadError(
                "L'identifiant du profil ne peut pas être vide.", status_code=422
            )
        try:
            with temporary_cv(file) as cv_path:
                recommendation = recommender.recommend(cv_path, k=limit)
        except CVUploadError:
            raise
        except UnsupportedCVError as error:
            raise CVUploadError(str(error), status_code=422) from error
        except Exception as error:
            raise PredictionError(
                "Le moteur n'a pas pu analyser le fichier CV."
            ) from error
        recommendation.profile["profile_id"] = profile_id
        _save_prediction(repository, recommendation)
        response = _to_response(profile_id, recommendation)
        top_score = (
            response.recommendations[0].score if response.recommendations else None
        )
        record_matching(ENGINE_VERSION, top_score)
        record_cv("ok")
        return response

    return application


app = create_app()
