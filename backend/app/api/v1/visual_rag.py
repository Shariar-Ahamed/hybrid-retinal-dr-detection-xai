"""FastAPI route for Visual RAG retinal image similarity search."""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import JSONResponse

from backend.app.api.v1.predict import (
    MIN_IMAGE_DIMENSION_PX,
    _decode_rgb_image,
    _read_bounded_upload,
    _to_validation_summary,
    _validate_upload_metadata,
)
from backend.app.core.config import Settings, get_settings
from backend.app.schemas.predict import ValidationSummary
from backend.app.schemas.visual_rag import (
    VisualReferenceMatchItem,
    VisualSearchErrorDetail,
    VisualSearchResponse,
)
from backend.app.services.image_validation_service import ImageValidationService
from backend.app.services.model_service import (
    ModelLoadError,
    ModelNotReadyError,
    ModelService,
)
from backend.app.services.visual_embedding_service import VisualEmbeddingService
from backend.app.services.visual_index_service import (
    IncompatibleVisualIndexError,
    VisualIndexError,
    VisualIndexNotReadyError,
    VisualIndexService,
)
from backend.app.services.visual_rag_service import (
    VisualRAGService,
    compute_image_bytes_sha256,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["visual-rag"])


def _error_response(
    status_code: int,
    code: str,
    message: str,
    validation: Optional[ValidationSummary] = None,
) -> JSONResponse:
    detail = VisualSearchErrorDetail(code=code, message=message, validation=validation)
    return JSONResponse(status_code=status_code, content={"detail": detail.model_dump()})


def _resolve_visual_services(
    request: Request,
) -> tuple[Settings, ImageValidationService, VisualRAGService]:
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()

    validation_service = getattr(request.app.state, "image_validation_service", None)
    if validation_service is None:
        validation_service = ImageValidationService()
        request.app.state.image_validation_service = validation_service

    visual_rag_service = getattr(request.app.state, "visual_rag_service", None)
    if visual_rag_service is None:
        model_service = getattr(request.app.state, "model_service", None)
        if model_service is None:
            model_service = ModelService(
                model_dir=settings.model_dir,
                default_variant=settings.default_model_variant,
                device_preference=settings.device,
            )
            request.app.state.model_service = model_service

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
        index_service.load_index(check_model_compatibility=True, raise_on_error=False)
        visual_rag_service = VisualRAGService(
            embedding_service=embedding_service,
            index_service=index_service,
            min_similarity_threshold=settings.visual_min_similarity_threshold,
        )
        request.app.state.visual_rag_service = visual_rag_service

    return settings, validation_service, visual_rag_service


@router.post(
    "/visual-rag/search",
    response_model=VisualSearchResponse,
    summary="Search visually similar retinal reference cases using FAISS embeddings",
    responses={
        400: {"model": VisualSearchErrorDetail, "description": "Unsupported format or corrupted image"},
        413: {"model": VisualSearchErrorDetail, "description": "Upload exceeds maximum size"},
        422: {"model": VisualSearchErrorDetail, "description": "Image failed quality/OOD validation or invalid parameters"},
        503: {"model": VisualSearchErrorDetail, "description": "Embedding model or visual index unavailable/incompatible"},
        500: {"model": VisualSearchErrorDetail, "description": "Unexpected visual search error"},
    },
)
async def search_similar_retinal_cases(
    request: Request,
    file: UploadFile = File(..., description="Retinal fundus query image (PNG, JPEG, BMP, TIFF, WEBP)"),
    top_k: int = Form(default=5, description="Number of nearest reference cases to return (1-20)"),
    icdr_grade: Optional[int] = Form(default=None, description="Optional ICDR grade filter (0-4)"),
):
    """Validate uploaded fundus scan, extract real CBAM embedding, and retrieve similar cases."""
    settings, validation_service, visual_rag_service = _resolve_visual_services(request)

    try:
        # 1. Validate query parameters
        if top_k < 1 or top_k > 20:
            return _error_response(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_parameters",
                message="top_k must be an integer between 1 and 20.",
            )
        if icdr_grade is not None and not (0 <= icdr_grade <= 4):
            return _error_response(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="unsupported_filter",
                message="icdr_grade filter must be an integer between 0 and 4.",
            )

        # 2. Validate file metadata & bounded size
        metadata_err = _validate_upload_metadata(file)
        if metadata_err is not None:
            return _error_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="unsupported_format",
                message=metadata_err,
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

        # 3. Validate quality & OOD gate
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

        # 4. Decode image & check dimensions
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

        # 5. Execute embedding & FAISS retrieval safely
        query_sha = compute_image_bytes_sha256(raw_bytes)
        try:
            search_result = visual_rag_service.search(
                image=pil_image,
                top_k=top_k,
                icdr_grade_filter=icdr_grade,
                query_sha256=query_sha,
            )
        except (ModelNotReadyError, ModelLoadError):
            logger.error("Visual embedding model unavailable or failed checkpoint integrity check.")
            return _error_response(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="visual_model_unavailable",
                message="Trained visual embedding model is unavailable. Similarity search cannot run.",
            )
        except IncompatibleVisualIndexError as exc:
            logger.error("Visual reference index incompatible: %s", exc)
            return _error_response(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="visual_index_incompatible",
                message="Visual reference index is incompatible with the active embedding model.",
            )
        except (VisualIndexNotReadyError, VisualIndexError) as exc:
            logger.error("Visual reference index unavailable: %s", exc)
            return _error_response(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="visual_index_unavailable",
                message="Visual retinal reference index is currently unavailable.",
            )

        return VisualSearchResponse(
            query_id=search_result.query_id,
            query_embedding_model=search_result.query_embedding_model,
            query_embedding_version=search_result.query_embedding_version,
            embedding_dimension=search_result.embedding_dimension,
            model_fingerprint=search_result.model_fingerprint,
            distance_metric=search_result.distance_metric,
            index_version=search_result.index_version,
            total_reference_cases_searched=search_result.total_reference_cases_searched,
            requested_top_k=search_result.requested_top_k,
            returned_count=search_result.returned_count,
            no_relevant_match=search_result.no_relevant_match,
            validation=validation_summary,
            results=[
                VisualReferenceMatchItem(
                    retrieval_rank=m.retrieval_rank,
                    case_id=m.case_id,
                    dataset_name=m.dataset_name,
                    similarity_score=m.similarity_score,
                    distance=m.distance,
                    icdr_grade=m.icdr_grade,
                    icdr_label=m.icdr_label,
                    image_reference=m.image_reference,
                    metadata=m.metadata,
                )
                for m in search_result.matches
            ],
            warnings=search_result.warnings,
            clinical_restrictions=search_result.clinical_restrictions,
            processing_duration_ms=search_result.processing_duration_ms,
        )
    except Exception:
        logger.exception("Unhandled error in /api/v1/visual-rag/search.")
        return _error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="visual_rag_error",
            message="An internal error occurred while searching similar retinal cases.",
        )
    finally:
        await file.close()
