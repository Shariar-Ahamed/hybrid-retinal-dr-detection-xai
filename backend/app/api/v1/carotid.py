"""POST /api/v1/carotid-marker: experimental carotid risk marker from one retinal photo."""

from __future__ import annotations

import logging

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from backend.app.api.v1.predict import _decode_rgb_image, _read_bounded_upload, _validate_upload_metadata
from backend.app.core.config import get_settings
from backend.app.services.carotid_service import CarotidModelNotReadyError, CarotidService
from backend.app.services.image_validation_service import ImageValidationService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["carotid"])


class CarotidTestResults(BaseModel):
    patients: int
    image_auc: float
    image_auc_low: float
    image_auc_high: float
    sensitivity: float
    specificity: float
    age_sex_auc: float
    image_age_sex_auc: float


class CarotidMarkerResponse(BaseModel):
    score: float = Field(..., ge=0, le=1, description="Model score, not a personal probability of disease")
    threshold: float
    above_cutoff: bool
    overlay_data_url: str
    test_results: CarotidTestResults
    dataset: str
    disclaimer: str = (
        "Experimental research output. It estimates carotid artery wall thickening, not heart attack or "
        "stroke. In testing, the photo added nothing beyond age and sex. Confirm with a clinical assessment."
    )


def _fail(code: int, name: str, message: str) -> HTTPException:
    return HTTPException(status_code=code, detail={"code": name, "message": message})


@router.post("/carotid-marker", response_model=CarotidMarkerResponse, summary="Experimental carotid risk marker")
async def carotid_marker(request: Request, file: UploadFile = File(...)) -> CarotidMarkerResponse:
    state = request.app.state
    settings = getattr(state, "settings", None) or get_settings()
    problem = _validate_upload_metadata(file)
    if problem:
        raise _fail(400, "unsupported_format", problem)
    raw = await _read_bounded_upload(file, int(settings.max_upload_size_mb) * 1024 * 1024)
    if not raw:
        raise _fail(400, "empty_upload", "Uploaded file is empty.")
    validator = getattr(state, "image_validation_service", None) or ImageValidationService()
    check = validator.validate(raw)
    if not check.is_valid:
        raise _fail(422, f"validation_{check.category}", check.reason)
    try:
        image = _decode_rgb_image(raw)
    except ValueError as exc:
        raise _fail(400, "invalid_image", str(exc)) from exc

    service = getattr(state, "carotid_service", None)
    if service is None:
        service = state.carotid_service = CarotidService(settings.model_dir)
    try:
        result = await run_in_threadpool(service.analyse, image)
    except CarotidModelNotReadyError as exc:
        logger.error("%s", exc)
        raise _fail(503, "model_not_ready", "The carotid model is not available on this server.") from exc

    tests = service.config["test_results"]
    photo = tests["image only"]
    return CarotidMarkerResponse(
        **result,
        dataset=service.config["dataset"],
        test_results=CarotidTestResults(
            patients=photo["patients"], image_auc=photo["AUC"], image_auc_low=photo["low"],
            image_auc_high=photo["high"], sensitivity=photo["sensitivity"], specificity=photo["specificity"],
            age_sex_auc=tests["age + sex only"]["AUC"], image_age_sex_auc=tests["image + age + sex"]["AUC"],
        ),
    )
