"""FastAPI application entrypoint for the PredictRX Retina backend."""

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from backend.app.api.v1.analysis import router as analysis_router
from backend.app.api.v1.auth import router as auth_router
from backend.app.api.v1.clinical_rag import router as clinical_rag_router
from backend.app.api.v1.health import router as health_router
from backend.app.api.v1.patients import router as patients_router
from backend.app.api.v1.predict import router as predict_router
from backend.app.api.v1.reports import router as reports_router
from backend.app.api.v1.scans import router as scans_router
from backend.app.api.v1.visual_rag import router as visual_rag_router
from backend.app.core.config import Settings, get_settings
from backend.app.core.database import DatabaseNotConfiguredError, run_alembic_migrations
from backend.app.db.session import DatabaseSessionManager
from backend.app.services.analysis_orchestrator import AnalysisOrchestrator
from backend.app.services.clinical_rag_service import ClinicalRAGService, GeminiLLMProvider
from backend.app.services.gradcam_service import GradCAMService
from backend.app.services.image_validation_service import ImageValidationService
from backend.app.services.model_service import ModelService
from backend.app.services.rag_retrieval import BGEEmbeddingProvider
from backend.app.services.storage_service import build_storage_service
from backend.app.services.visual_embedding_service import VisualEmbeddingService
from backend.app.services.visual_index_service import VisualIndexService
from backend.app.services.visual_rag_service import VisualRAGService


def _build_clinical_rag_service(settings: Settings) -> ClinicalRAGService:
    llm_provider = (
        GeminiLLMProvider(settings.gemini_api_key.get_secret_value())
        if settings.gemini_api_key is not None
        and settings.gemini_api_key.get_secret_value().strip()
        else None
    )
    return ClinicalRAGService(
        guidelines_dir=settings.clinical_guidelines_dir,
        index_dir=settings.clinical_index_dir,
        embedding_provider=BGEEmbeddingProvider(model_name=settings.rag_embedding_model),
        llm_provider=llm_provider,
        rrf_k=settings.rag_rrf_k,
        min_semantic_score=settings.rag_min_semantic_score,
        min_lexical_overlap=settings.rag_min_lexical_overlap,
        llm_timeout_seconds=settings.rag_llm_timeout_seconds,
    )


def _build_visual_rag_service(
    settings: Settings,
    model_service: ModelService,
    validation_service: ImageValidationService,
    load_index: bool = False,
) -> VisualRAGService:
    embedding_service = VisualEmbeddingService(
        model_service=model_service,
        variant=settings.visual_embedding_variant,
        embedding_layer=settings.visual_embedding_layer,
        use_ben_graham=settings.visual_use_ben_graham,
    )
    index_service = VisualIndexService(
        index_dir=settings.visual_index_dir,
        embedding_service=embedding_service,
        validation_service=validation_service,
    )
    if load_index:
        index_service.load_index(check_model_compatibility=True, raise_on_error=False)
    return VisualRAGService(
        embedding_service=embedding_service,
        index_service=index_service,
        min_similarity_threshold=settings.visual_min_similarity_threshold,
    )


def create_app(custom_settings: Optional[Settings] = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI):
        fastapi_app.state.settings = settings
        db_manager = DatabaseSessionManager(settings=settings)
        if db_manager.configured and (
            settings.db_auto_init_on_startup
            or settings.environment in ("production", "staging")
        ):
            raw_db_url = settings.get_database_url()
            if raw_db_url:
                run_alembic_migrations(raw_db_url)
        fastapi_app.state.db_manager = db_manager
        fastapi_app.state.storage_service = build_storage_service(settings)
        model_service = ModelService(
            model_dir=settings.model_dir,
            default_variant=settings.default_model_variant,
            device_preference=settings.device,
        )
        if settings.auto_load_model_on_startup:
            # Never crash API startup if a checkpoint is missing or corrupted;
            # readiness status is surfaced safely via GET /api/v1/health.
            model_service.load_model(
                variant=settings.default_model_variant,
                raise_on_error=False,
            )
        fastapi_app.state.model_service = model_service
        val_svc = ImageValidationService()
        fastapi_app.state.image_validation_service = val_svc
        fastapi_app.state.gradcam_service = GradCAMService()

        clinical_rag_service = _build_clinical_rag_service(settings)
        if settings.rag_auto_initialize_on_startup:
            clinical_rag_service.initialize(raise_on_error=False)
        fastapi_app.state.clinical_rag_service = clinical_rag_service

        visual_rag_svc = _build_visual_rag_service(
            settings,
            model_service=model_service,
            validation_service=val_svc,
            load_index=settings.visual_auto_load_index_on_startup,
        )
        fastapi_app.state.visual_rag_service = visual_rag_svc
        fastapi_app.state.analysis_orchestrator = AnalysisOrchestrator(
            model_service=model_service,
            gradcam_service=fastapi_app.state.gradcam_service,
            visual_rag_service=visual_rag_svc,
            clinical_rag_service=clinical_rag_service,
        )
        try:
            yield
        finally:
            db_manager.dispose()

    application = FastAPI(
        title=settings.app_name,
        description=settings.app_description,
        version=settings.app_version,
        lifespan=lifespan,
    )

    # Pre-populate state for non-lifespan test invocations as well
    application.state.settings = settings
    application.state.db_manager = DatabaseSessionManager(settings=settings)
    application.state.storage_service = build_storage_service(settings)
    pre_model_svc = ModelService(
        model_dir=settings.model_dir,
        default_variant=settings.default_model_variant,
        device_preference=settings.device,
    )
    pre_val_svc = ImageValidationService()
    pre_cam_svc = GradCAMService()
    pre_crag_svc = _build_clinical_rag_service(settings)
    pre_vrag_svc = _build_visual_rag_service(
        settings,
        model_service=pre_model_svc,
        validation_service=pre_val_svc,
        load_index=False,
    )
    application.state.model_service = pre_model_svc
    application.state.image_validation_service = pre_val_svc
    application.state.gradcam_service = pre_cam_svc
    application.state.clinical_rag_service = pre_crag_svc
    application.state.visual_rag_service = pre_vrag_svc
    application.state.analysis_orchestrator = AnalysisOrchestrator(
        model_service=pre_model_svc,
        gradcam_service=pre_cam_svc,
        visual_rag_service=pre_vrag_svc,
        clinical_rag_service=pre_crag_svc,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=settings.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(DatabaseNotConfiguredError)
    async def _db_not_configured_handler(
        _request: Request,
        exc: DatabaseNotConfiguredError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "detail": {
                    "code": "database_unavailable",
                    "message": str(exc),
                }
            },
        )

    @application.exception_handler(SQLAlchemyError)
    async def _sqlalchemy_error_handler(
        _request: Request,
        _exc: SQLAlchemyError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "detail": {
                    "code": "database_error",
                    "message": "Database service is temporarily unavailable.",
                }
            },
        )

    application.include_router(health_router, prefix=settings.api_v1_prefix)
    application.include_router(auth_router, prefix=settings.api_v1_prefix)
    application.include_router(patients_router, prefix=settings.api_v1_prefix)
    application.include_router(scans_router, prefix=settings.api_v1_prefix)
    application.include_router(predict_router, prefix=settings.api_v1_prefix)
    application.include_router(clinical_rag_router, prefix=settings.api_v1_prefix)
    application.include_router(visual_rag_router, prefix=settings.api_v1_prefix)
    application.include_router(analysis_router, prefix=settings.api_v1_prefix)
    application.include_router(reports_router, prefix=settings.api_v1_prefix)

    @application.get("/", tags=["root"])
    def root():
        return {
            "app_name": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "health_url": f"{settings.api_v1_prefix}/health",
            "docs_url": "/docs",
        }

    return application


app = create_app()
