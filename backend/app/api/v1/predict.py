"""Retinal diabetic retinopathy prediction and Grad-CAM API routes."""

from __future__ import annotations

import io
import logging
import math
from pathlib import Path
import time
from typing import List, Optional
import uuid

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import JSONResponse
from PIL import Image, ImageOps, UnidentifiedImageError

from backend.app.core.config import Settings, get_settings
from backend.app.schemas.predict import (
    GradCAMPayload,
    ImageDimensions,
    ModelMetadataPayload,
    PredictErrorDetail,
    PredictResponse,
    ProbabilityItem,
    ValidationSummary,
)
from backend.app.services.gradcam_service import GradCAMError, GradCAMService
from backend.app.services.image_validation_service import (
    ImageValidationResult,
    ImageValidationService,
)
from backend.app.services.model_service import (
    ModelLoadError,
    ModelNotReadyError,
    ModelService,
    UnsupportedModelVariantError,
)
from src.preprocess import DR_CLASS_NAMES

logger = logging.getLogger(__name__)

router = APIRouter(tags=["prediction"])

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
MIN_IMAGE_DIMENSION_PX = 32
LOW_CONFIDENCE_THRESHOLD = 0.70
_READ_CHUNK_BYTES = 1024 * 1024  # 1 MiB


def _error_response(
    status_code: int,
    code: str,
    message: str,
    validation: Optional[ValidationSummary] = None,
) -> JSONResponse:
    detail = PredictErrorDetail(code=code, message=message, validation=validation)
    return JSONResponse(status_code=status_code, content={"detail": detail.model_dump()})


def _resolve_services(
    request: Request,
) -> tuple[Settings, ModelService, ImageValidationService, GradCAMService]:
    settings = getattr(request.app.state, "settings", None) or get_settings()

    model_service = getattr(request.app.state, "model_service", None)
    if model_service is None:
        model_service = ModelService(
            model_dir=settings.model_dir,
            default_variant=settings.default_model_variant,
            device_preference=settings.device,
        )
        request.app.state.model_service = model_service

    validation_service = getattr(request.app.state, "image_validation_service", None)
    if validation_service is None:
        validation_service = ImageValidationService()
        request.app.state.image_validation_service = validation_service

    gradcam_service = getattr(request.app.state, "gradcam_service", None)
    if gradcam_service is None:
        gradcam_service = GradCAMService()
        request.app.state.gradcam_service = gradcam_service

    return settings, model_service, validation_service, gradcam_service


async def _read_bounded_upload(file: UploadFile, max_bytes: int) -> bytes:
    """Read uploaded bytes in chunks, stopping immediately if size exceeds limit."""
    chunks: List[bytes] = []
    total_read = 0
    while True:
        chunk = await file.read(_READ_CHUNK_BYTES)
        if not chunk:
            break
        total_read += len(chunk)
        if total_read > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Uploaded image exceeds maximum allowed size.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _to_validation_summary(result: ImageValidationResult) -> ValidationSummary:
    return ValidationSummary(
        is_valid=result.is_valid,
        category=result.category,
        reason=result.reason,
        passed_checks=list(result.passed_checks),
        failed_checks=list(result.failed_checks),
        metrics=dict(result.metrics),
        thresholds=dict(result.thresholds),
    )


def _validate_upload_metadata(file: UploadFile) -> Optional[str]:
    """Return an error reason if file extension or declared MIME type is unsupported."""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix and suffix not in ALLOWED_IMAGE_EXTENSIONS:
        return f"Unsupported file extension '{suffix}'. Allowed: PNG, JPG, JPEG, BMP, TIFF, WEBP."

    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type and content_type != "application/octet-stream":
        if not content_type.startswith("image/"):
            return f"Unsupported content type '{content_type}'. An image file is required."

    return None


def _decode_rgb_image(raw_bytes: bytes) -> Image.Image:
    """Decode raw uploaded bytes into an orientation-normalized RGB PIL image."""
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            return img.convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError("Unable to decode image file. Upload a valid PNG/JPEG retinal image.") from exc


def _build_probabilities_list(prob_pct_map: dict[str, float]) -> List[ProbabilityItem]:
    items: List[ProbabilityItem] = []
    for grade in range(len(DR_CLASS_NAMES)):
        label = DR_CLASS_NAMES[grade]
        pct = float(prob_pct_map.get(label, 0.0))
        if not math.isfinite(pct):
            raise ValueError("Model produced non-finite class probabilities.")
        pct = max(0.0, min(100.0, pct))
        prob = max(0.0, min(1.0, pct / 100.0))
        items.append(
            ProbabilityItem(
                grade=grade,
                label=label,
                probability=round(prob, 6),
                percentage=round(pct, 2),
            )
        )
    return items


@router.post(
    "/predict",
    response_model=PredictResponse,
    summary="Run retinal DR prediction and Grad-CAM explainability",
    responses={
        400: {"model": PredictErrorDetail, "description": "Unsupported format or corrupted image"},
        413: {"model": PredictErrorDetail, "description": "Uploaded file exceeds size limit"},
        422: {"model": PredictErrorDetail, "description": "Low-quality, OOD, or invalid parameter"},
        503: {"model": PredictErrorDetail, "description": "Model checkpoint unavailable or invalid"},
        500: {"model": PredictErrorDetail, "description": "Unexpected inference or Grad-CAM error"},
    },
)
async def predict_retinal_dr(
    request: Request,
    file: UploadFile = File(..., description="Retinal fundus image file (PNG, JPEG, BMP, TIFF, WEBP)"),
    model_variant: Optional[str] = Form(default=None, description="CNN-CBAM backbone variant"),
    use_ben_graham: bool = Form(default=True, description="Apply Ben Graham preprocessing"),
    include_gradcam: bool = Form(default=True, description="Generate Grad-CAM heatmap and overlay"),
    overlay_opacity: Optional[float] = Form(default=None, description="Grad-CAM overlay opacity in [0.0, 1.0]"),
    target_class: Optional[int] = Form(default=None, description="Optional ICDR target class (0-4) for Grad-CAM"),
):
    """Execute validation, preprocessing, 5-stage ICDR classification, and Grad-CAM."""
    started_at = time.perf_counter()
    analysis_id = f"anl_{uuid.uuid4().hex[:12]}"
    settings, model_service, validation_service, gradcam_service = _resolve_services(request)

    try:
        # 1. Validate parameter ranges early
        effective_opacity = (
            settings.default_gradcam_opacity if overlay_opacity is None else float(overlay_opacity)
        )
        if not math.isfinite(effective_opacity) or not (0.0 <= effective_opacity <= 1.0):
            return _error_response(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_parameters",
                message="overlay_opacity must be a finite number between 0.0 and 1.0.",
            )

        if target_class is not None and not (0 <= target_class <= 4):
            return _error_response(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_parameters",
                message="target_class must be an integer between 0 and 4.",
            )

        # 2. Validate file metadata and bounded size
        metadata_error = _validate_upload_metadata(file)
        if metadata_error is not None:
            return _error_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="unsupported_format",
                message=metadata_error,
            )

        max_upload_bytes = int(settings.max_upload_size_mb) * 1024 * 1024
        try:
            raw_bytes = await _read_bounded_upload(file, max_upload_bytes)
        except HTTPException as exc:
            if exc.status_code == status.HTTP_413_CONTENT_TOO_LARGE:
                return _error_response(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    code="payload_too_large",
                    message=(
                        f"Uploaded image exceeds maximum allowed size of "
                        f"{settings.max_upload_size_mb} MB."
                    ),
                )
            raise

        if not raw_bytes:
            return _error_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="empty_upload",
                message="Uploaded file is empty.",
            )

        # 3. Validate model variant name before running heavy inference
        resolved_variant = model_variant or model_service.default_variant
        try:
            model_service._validate_variant(resolved_variant)
        except UnsupportedModelVariantError as exc:
            return _error_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="unsupported_model_variant",
                message=str(exc),
            )

        # 4. Run quality & OOD validation gate
        validation_result = validation_service.validate(raw_bytes)
        validation_summary = _to_validation_summary(validation_result)

        if validation_result.category == "invalid":
            return _error_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="invalid_image",
                message=validation_result.reason,
                validation=validation_summary,
            )

        if not validation_result.is_valid:
            return _error_response(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code=f"validation_{validation_result.category}",
                message=validation_result.reason,
                validation=validation_summary,
            )

        # 5. Decode image and check minimum dimensions
        try:
            pil_image = _decode_rgb_image(raw_bytes)
        except ValueError as exc:
            return _error_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="invalid_image",
                message=str(exc),
                validation=validation_summary,
            )

        width, height = pil_image.size
        if width < MIN_IMAGE_DIMENSION_PX or height < MIN_IMAGE_DIMENSION_PX:
            return _error_response(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_dimensions",
                message=(
                    f"Image dimensions ({width}x{height}) are too small; "
                    f"minimum {MIN_IMAGE_DIMENSION_PX}x{MIN_IMAGE_DIMENSION_PX} pixels required."
                ),
                validation=validation_summary,
            )

        # 6. Load model safely (never falls back to untrained weights) & run inference
        try:
            if include_gradcam:
                model = model_service.get_or_load_model(variant=resolved_variant, auto_load=True)
                input_tensor = model_service.preprocess_for_inference(
                    pil_image,
                    use_ben_graham=use_ben_graham,
                )
                model_lock = model_service.get_model_lock(variant=resolved_variant)
                cam_result = gradcam_service.generate(
                    model=model,
                    input_tensor=input_tensor,
                    original_image=pil_image,
                    overlay_opacity=effective_opacity,
                    target_class=target_class,
                    model_lock=model_lock,
                )
                predicted_grade = cam_result.predicted_grade
                predicted_label = cam_result.predicted_label
                confidence_pct = cam_result.confidence
                probabilities = _build_probabilities_list(cam_result.probabilities)
                gradcam_payload: Optional[GradCAMPayload] = GradCAMPayload(
                    target_class=cam_result.target_class,
                    target_class_label=cam_result.target_class_label,
                    target_layer=cam_result.target_layer,
                    activation_shape=cam_result.activation_shape,
                    heatmap_dimensions=ImageDimensions(
                        width=cam_result.original_width,
                        height=cam_result.original_height,
                    ),
                    overlay_opacity=cam_result.overlay_opacity,
                    heatmap_data_url=cam_result.heatmap_data_url,
                    overlay_data_url=cam_result.overlay_data_url,
                )
            else:
                pred_result = model_service.predict(
                    image=pil_image,
                    variant=resolved_variant,
                    use_ben_graham=use_ben_graham,
                    auto_load=True,
                )
                predicted_grade = pred_result.grade
                predicted_label = pred_result.grade_name
                confidence_pct = pred_result.confidence
                probabilities = _build_probabilities_list(pred_result.probabilities)
                gradcam_payload = None
        except ModelNotReadyError:
            logger.error("Model '%s' checkpoint unavailable for prediction (%s).", resolved_variant, analysis_id)
            return _error_response(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="model_not_ready",
                message=(
                    f"Trained model weights for variant '{resolved_variant}' are unavailable. "
                    "Clinical prediction cannot be performed."
                ),
            )
        except ModelLoadError as exc:
            logger.error("Model '%s' load failed (%s): %s", resolved_variant, analysis_id, exc)
            return _error_response(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="model_load_failed",
                message=(
                    f"Trained model weights for variant '{resolved_variant}' failed integrity "
                    "loading. Clinical prediction cannot be performed."
                ),
            )
        except GradCAMError as exc:
            logger.error("Grad-CAM failed for '%s' (%s): %s", resolved_variant, analysis_id, exc)
            return _error_response(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                code="gradcam_failed",
                message="Explainability heatmap generation failed during inference.",
            )

        if not math.isfinite(confidence_pct):
            logger.error("Non-finite confidence encountered for %s.", analysis_id)
            return _error_response(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                code="inference_invalid_output",
                message="Model inference produced invalid numerical output.",
            )

        confidence_pct = max(0.0, min(100.0, float(confidence_pct)))
        confidence = max(0.0, min(1.0, confidence_pct / 100.0))

        # 7. Populate clinical review safeguard warnings
        warnings: List[str] = []
        if confidence < LOW_CONFIDENCE_THRESHOLD:
            warnings.append(
                f"Low model confidence ({confidence_pct:.1f}% < 70%). "
                "Human-in-the-loop specialist review is strongly recommended."
            )
        if predicted_grade >= 3:
            warnings.append(
                f"Referable vision-threatening severity detected ({predicted_label}). "
                "Prioritize ophthalmology evaluation."
            )

        duration_ms = round((time.perf_counter() - started_at) * 1000.0, 2)
        return PredictResponse(
            analysis_id=analysis_id,
            predicted_grade=predicted_grade,
            predicted_label=predicted_label,
            confidence=round(confidence, 6),
            confidence_percentage=round(confidence_pct, 2),
            probabilities=probabilities,
            validation=validation_summary,
            image_dimensions=ImageDimensions(width=width, height=height),
            gradcam=gradcam_payload,
            model=ModelMetadataPayload(
                variant=resolved_variant,
                device=str(model_service.device),
                use_ben_graham=use_ben_graham,
            ),
            processing_duration_ms=duration_ms,
            warnings=warnings,
        )
    except Exception:
        logger.exception("Unhandled error in /api/v1/predict (%s).", analysis_id)
        return _error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="internal_error",
            message="An internal error occurred while processing the retinal image.",
        )
    finally:
        await file.close()
