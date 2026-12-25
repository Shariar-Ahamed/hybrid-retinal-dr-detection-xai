"""Version 1 health-check endpoint."""

from datetime import datetime, timezone
from fastapi import APIRouter, Request

from backend.app.core.config import Settings, get_settings
from backend.app.db.session import resolve_db_manager
from backend.app.schemas.health import (
    DatabaseHealthStatus,
    DeviceHealthStatus,
    HealthResponse,
    ModelHealthStatus,
    StorageHealthStatus,
)
from backend.app.services.model_service import ModelService
from backend.app.services.storage_service import verify_storage_readiness


router = APIRouter(tags=["health"])


def _resolve_services(request: Request) -> tuple[Settings, ModelService]:
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    model_service: ModelService = getattr(request.app.state, "model_service", None)
    if model_service is None:
        model_service = ModelService(
            model_dir=settings.model_dir,
            default_variant=settings.default_model_variant,
            device_preference=settings.device,
        )
        request.app.state.model_service = model_service
    return settings, model_service


@router.get("/health", response_model=HealthResponse, summary="Backend & model readiness check")
def health_check(request: Request) -> HealthResponse:
    """
    Return API status, application metadata, device info, and model readiness.

    Does not crash if trained checkpoints are unavailable; instead reports
    `status="degraded"` and `model.ready=False`.
    """
    settings, model_service = _resolve_services(request)
    model_status = model_service.get_status(settings.default_model_variant)
    device_info = model_service.get_device_info()

    db_manager = resolve_db_manager(request)
    if not db_manager.configured:
        db_health = DatabaseHealthStatus(
            configured=False,
            connected=False,
            status="unconfigured",
        )
    else:
        connected = db_manager.is_healthy()
        db_health = DatabaseHealthStatus(
            configured=True,
            connected=connected,
            status="connected" if connected else "unreachable",
        )

    storage_readiness = verify_storage_readiness(
        settings,
        require_persistent_mount=(settings.environment == "production"),
    )
    storage_health = StorageHealthStatus(
        backend=storage_readiness.backend,
        ready=storage_readiness.ready,
        durable=storage_readiness.durable,
        status=storage_readiness.status,
    )

    storage_ok = (
        storage_health.ready and storage_health.durable
        if settings.environment == "production"
        else storage_health.ready
    )
    overall_status = (
        "ok"
        if (
            model_status.ready
            and (not db_health.configured or db_health.connected)
            and storage_ok
        )
        else "degraded"
    )

    return HealthResponse(
        status=overall_status,
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        timestamp=datetime.now(timezone.utc).isoformat(),
        model=ModelHealthStatus(
            ready=model_status.ready,
            status=model_status.status,
            active_variant=model_status.variant,
            available_variants=model_service.available_checkpoints(),
            checkpoint_path=model_status.checkpoint_path,
            checkpoint_exists=model_status.checkpoint_exists,
            error=model_status.error,
        ),
        device=DeviceHealthStatus(**device_info),
        database=db_health,
        storage=storage_health,
    )
