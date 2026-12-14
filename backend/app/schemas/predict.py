"""Pydantic response and validation schemas for retinal DR prediction endpoints."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ProbabilityItem(BaseModel):
    """Per-class ICDR probability entry."""

    grade: int = Field(..., ge=0, le=4, description="ICDR grade index (0 to 4)")
    label: str = Field(..., description="ICDR stage label")
    probability: float = Field(..., ge=0.0, le=1.0, description="Class probability in [0, 1]")
    percentage: float = Field(..., ge=0.0, le=100.0, description="Class probability percentage")


class ImageDimensions(BaseModel):
    """Pixel dimensions of an image or map."""

    width: int = Field(..., gt=0)
    height: int = Field(..., gt=0)


class ValidationSummary(BaseModel):
    """Structured image quality and OOD gate result."""

    is_valid: bool
    category: Literal["valid", "low_quality", "ood", "invalid"]
    reason: str
    passed_checks: List[str] = Field(default_factory=list)
    failed_checks: List[str] = Field(default_factory=list)
    metrics: Dict[str, Any] = Field(default_factory=dict)
    thresholds: Dict[str, Any] = Field(default_factory=dict)


class GradCAMPayload(BaseModel):
    """Grad-CAM explainability payload with heatmap and blended overlay."""

    target_class: int = Field(..., ge=0, le=4)
    target_class_label: str
    target_layer: str
    activation_shape: List[int] = Field(default_factory=list)
    heatmap_dimensions: ImageDimensions
    overlay_opacity: float = Field(..., ge=0.0, le=1.0)
    heatmap_data_url: str = Field(..., description="Base64-encoded PNG data URL of normalized heatmap")
    overlay_data_url: str = Field(..., description="Base64-encoded PNG data URL of blended overlay")


class ModelMetadataPayload(BaseModel):
    """Non-sensitive runtime metadata about the loaded CNN-CBAM model."""

    variant: str
    architecture: str = "HybridDRPredictor (CNN Backbone + CBAM)"
    device: str
    use_ben_graham: bool


class PredictResponse(BaseModel):
    """Successful prediction response for POST /api/v1/predict."""

    analysis_id: str
    status: Literal["completed"] = "completed"
    predicted_grade: int = Field(..., ge=0, le=4)
    predicted_label: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    confidence_percentage: float = Field(..., ge=0.0, le=100.0)
    probabilities: List[ProbabilityItem]
    validation: ValidationSummary
    image_dimensions: ImageDimensions
    gradcam: Optional[GradCAMPayload] = None
    model: ModelMetadataPayload
    processing_duration_ms: float = Field(..., ge=0.0)
    warnings: List[str] = Field(default_factory=list)
    clinical_disclaimer: str = Field(
        default=(
            "Decision-support output only. Not a standalone clinical diagnosis; "
            "verify findings with a qualified ophthalmologist."
        )
    )


class PredictErrorDetail(BaseModel):
    """Structured error body for validation, model-readiness, or upload failures."""

    code: str
    message: str
    validation: Optional[ValidationSummary] = None
