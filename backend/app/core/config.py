"""Application configuration loaded from environment variables."""

from functools import lru_cache
import json
import os
from pathlib import Path
import secrets
from typing import Annotated, List, Literal, Optional, Union
from urllib.parse import urlsplit, urlunsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


REPO_ROOT = Path(__file__).resolve().parents[3]
SUPPORTED_MODEL_VARIANTS = ("efficientnet_b0", "densenet121", "resnet50")
_EPHEMERAL_DEV_JWT_SECRET = secrets.token_urlsafe(48)


def sanitize_database_url(raw_url: Optional[str]) -> str:
    """Mask database credentials before logging or diagnostics."""
    if not raw_url:
        return "unconfigured"
    try:
        parts = urlsplit(raw_url)
        if parts.password is not None:
            user = parts.username or ""
            host = parts.hostname or ""
            port = f":{parts.port}" if parts.port else ""
            netloc = f"{user}:***@{host}{port}" if user else f"***@{host}{port}"
            return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
        return raw_url
    except Exception:
        return "<redacted-database-url>"


class Settings(BaseSettings):
    """Runtime settings for the PredictRX Retina FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), str(REPO_ROOT / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="PredictRX Retina API")
    app_description: str = Field(
        default="Modular FastAPI backend for Hybrid CNN-CBAM Retinal DR Detection & OOD Validation."
    )
    app_version: str = Field(default="0.1.0")
    api_v1_prefix: str = Field(default="/api/v1")
    environment: Literal["development", "staging", "production", "test"] = Field(
        default="development"
    )

    model_dir: Path = Field(default=REPO_ROOT / "models")
    default_model_variant: Literal["efficientnet_b0", "densenet121", "resnet50"] = Field(
        default="efficientnet_b0"
    )
    device: Literal["auto", "cpu", "cuda"] = Field(default="auto")
    auto_load_model_on_startup: bool = Field(default=True)
    max_upload_size_mb: int = Field(default=20, ge=1, le=100)
    default_gradcam_opacity: float = Field(default=0.45, ge=0.0, le=1.0)

    # Clinical RAG settings
    clinical_guidelines_dir: Path = Field(default=REPO_ROOT / "backend" / "data" / "clinical_guidelines")
    clinical_index_dir: Path = Field(default=REPO_ROOT / "backend" / "data" / "clinical_index")
    rag_embedding_model: str = Field(default="BAAI/bge-small-en-v1.5")
    rag_auto_initialize_on_startup: bool = Field(default=True)
    rag_rrf_k: int = Field(default=60, ge=1, le=200)
    rag_min_semantic_score: float = Field(default=0.58, ge=0.0, le=1.0)
    rag_min_lexical_overlap: float = Field(default=0.35, ge=0.0, le=1.0)
    rag_llm_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    gemini_api_key: Optional[SecretStr] = Field(default=None, exclude=True)

    # Visual RAG settings
    visual_reference_dir: Path = Field(
        default=REPO_ROOT / "backend" / "data" / "visual_reference" / "idrid"
    )
    visual_index_dir: Path = Field(default=REPO_ROOT / "backend" / "data" / "visual_index")
    visual_embedding_variant: Literal["efficientnet_b0", "densenet121", "resnet50"] = Field(
        default="efficientnet_b0"
    )
    visual_embedding_layer: Literal["cbam_pooled", "penultimate_256d"] = Field(
        default="cbam_pooled"
    )
    visual_use_ben_graham: bool = Field(default=True)
    visual_min_similarity_threshold: float = Field(default=0.35, ge=-1.0, le=1.0)
    visual_auto_load_index_on_startup: bool = Field(default=True)

    # Private retinal scan & artifact storage configuration (never inside static public folders)
    storage_backend: Literal["local_private", "s3_private"] = Field(default="local_private")
    private_storage_dir: Path = Field(default=REPO_ROOT / "backend" / "storage" / "private")
    s3_private_bucket: Optional[str] = Field(default=None)
    s3_region: Optional[str] = Field(default=None)

    cors_origins: Annotated[List[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8501",
            "http://127.0.0.1:8501",
            "https://hybrid-retinal-dr-detection-xai.vercel.app",
            "https://xai.shariarahamed.com",
        ]
    )
    cors_origin_regex: Optional[str] = Field(default=r"^https://.*\.vercel\.app$")

    # PostgreSQL database configuration
    database_url: Optional[SecretStr] = Field(default=None, exclude=True)
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=50)
    db_pool_timeout_seconds: int = Field(default=30, ge=1, le=120)
    db_pool_recycle_seconds: int = Field(default=1800, ge=60, le=86400)
    db_connect_timeout_seconds: int = Field(default=10, ge=1, le=60)
    db_sslmode: Optional[str] = Field(default=None)
    db_echo: bool = Field(default=False)
    db_auto_init_on_startup: bool = Field(default=False)

    # Authentication, session cookies & CSRF configuration
    auth_jwt_secret: Optional[SecretStr] = Field(default=None, exclude=True)
    auth_jwt_algorithm: str = Field(default="HS256")
    auth_access_token_expire_minutes: int = Field(default=15, ge=1, le=120)
    auth_refresh_token_expire_days: int = Field(default=7, ge=1, le=90)
    auth_refresh_token_remember_days: int = Field(default=30, ge=1, le=90)
    auth_access_cookie_name: str = Field(default="predictrx_access_token")
    auth_refresh_cookie_name: str = Field(default="predictrx_refresh_token")
    auth_csrf_cookie_name: str = Field(default="predictrx_csrf_token")
    auth_csrf_header_name: str = Field(default="X-CSRF-Token")
    auth_cookie_secure: Optional[bool] = Field(default=None)
    auth_cookie_samesite: Literal["lax", "strict", "none"] = Field(default="lax")
    auth_cookie_domain: Optional[str] = Field(default=None)

    def get_database_url(self) -> Optional[str]:
        if self.database_url is None:
            return None
        val = self.database_url.get_secret_value().strip()
        return val or None

    def get_sanitized_database_url(self) -> str:
        return sanitize_database_url(self.get_database_url())

    def get_jwt_secret(self) -> str:
        raw = (
            self.auth_jwt_secret.get_secret_value().strip()
            if self.auth_jwt_secret is not None
            else ""
        )
        if raw:
            if len(raw) < 32 and self.environment == "production":
                raise ValueError("AUTH_JWT_SECRET must be at least 32 characters in production.")
            return raw
        if self.environment == "production":
            raise ValueError("AUTH_JWT_SECRET must be explicitly set in production.")
        return _EPHEMERAL_DEV_JWT_SECRET

    @property
    def effective_cookie_secure(self) -> bool:
        if self.auth_cookie_secure is not None:
            return self.auth_cookie_secure
        return self.environment == "production"

    @property
    def effective_cookie_samesite(self) -> Literal["lax", "strict", "none"]:
        if "auth_cookie_samesite" in self.model_fields_set:
            return self.auth_cookie_samesite
        if self.environment == "production":
            return "none"
        return self.auth_cookie_samesite

    @field_validator(
        "model_dir",
        "clinical_guidelines_dir",
        "clinical_index_dir",
        "visual_reference_dir",
        "visual_index_dir",
        "private_storage_dir",
        mode="before",
    )
    @classmethod
    def _resolve_model_dir(cls, value: Union[str, Path]) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = (REPO_ROOT / path).resolve()
        return path

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Union[str, List[str]]) -> List[str]:
        if isinstance(value, str):
            raw = value.strip()
            if raw.startswith("["):
                parsed = json.loads(raw)
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ORIGINS JSON must be a list of origin strings.")
                origins = [str(origin).strip() for origin in parsed if str(origin).strip()]
            else:
                origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
        else:
            origins = [str(origin).strip() for origin in value if str(origin).strip()]
        if any(origin == "*" for origin in origins):
            raise ValueError("Wildcard '*' CORS origin is forbidden when allow_credentials=True.")
        return origins

    @model_validator(mode="after")
    def _enforce_huggingface_cpu_safeguard(self) -> "Settings":
        # ZeroGPU / CPU Spaces safeguard: avoid probing CUDA during lifespan startup inside HF Spaces
        if os.environ.get("SPACE_ID") and self.device == "auto":
            self.device = "cpu"
        if self.auth_cookie_samesite == "none" and not self.effective_cookie_secure:
            raise ValueError("AUTH_COOKIE_SAMESITE='none' requires AUTH_COOKIE_SECURE=true.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
