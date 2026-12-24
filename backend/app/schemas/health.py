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


class DatabaseHealthStatus(BaseModel):
    """Sanitized database connectivity status (never exposes URLs or credentials)."""

    configured: bool
    connected: bool
    status: Literal["connected", "unconfigured", "unreachable"]


class StorageHealthStatus(BaseModel):
    """Sanitized private storage readiness & durability status (never exposes paths)."""

    backend: str
    ready: bool
    durable: bool
    status: str


class HealthResponse(BaseModel):
    """Top-level response payload for GET /api/v1/health."""

    status: Literal["ok", "degraded"]
    app_name: str
    version: str
    environment: str
    timestamp: str
    model: ModelHealthStatus
    device: DeviceHealthStatus
    database: Optional[DatabaseHealthStatus] = None
    storage: Optional[StorageHealthStatus] = None
