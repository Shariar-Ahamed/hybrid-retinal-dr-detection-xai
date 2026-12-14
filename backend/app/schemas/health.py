"""Health-check response schemas."""

from typing import Dict, Literal, Optional
from pydantic import BaseModel


class ModelHealthStatus(BaseModel):
    """Status of the active model variant and available checkpoints."""

    ready: bool
    status: str
    active_variant: str
    available_variants: Dict[str, bool]
    checkpoint_path: str
    checkpoint_exists: bool
    error: Optional[str] = None


class DeviceHealthStatus(BaseModel):
    """Execution device capabilities and selection."""

    configured: str
    resolved: str
    cuda_available: bool
    device_name: str


class HealthResponse(BaseModel):
    """Top-level response payload for GET /api/v1/health."""

    status: Literal["ok", "degraded"]
    app_name: str
    version: str
    environment: str
    timestamp: str
    model: ModelHealthStatus
    device: DeviceHealthStatus
