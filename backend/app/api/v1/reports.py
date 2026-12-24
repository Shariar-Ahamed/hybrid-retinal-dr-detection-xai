"""ReportLab clinical PDF export routes for persisted and immediate DR analyses."""

from __future__ import annotations

import base64
import io
from pathlib import Path
import sys
from typing import List, Optional

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[4]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.knowledge_graph import DR_KNOWLEDGE_BASE  # noqa: E402
from app.report_generator import generate_pdf_report  # noqa: E402
from backend.app.api.deps import get_current_active_user  # noqa: E402
from backend.app.api.v1.scans import _resolve_storage, _scan_error  # noqa: E402
from backend.app.db.session import get_db  # noqa: E402
from backend.app.models.user import User  # noqa: E402
from backend.app.services.scan_persistence_service import (  # noqa: E402
    ScanPersistenceService,
    ScreeningPersistenceError,
)

router = APIRouter(tags=["reports"])


class AdHocReportPdfRequest(BaseModel):
    """Payload for generating a clinical screening PDF from an immediate analysis."""

    analysis_id: Optional[str] = Field(default=None, max_length=120)
    patient_name: str = Field(default="De-Identified Screening Case", max_length=120)
    patient_id: str = Field(default="DR-SESSION", max_length=80)
    patient_age: str = Field(default="N/A", max_length=24)
    patient_gender: str = Field(default="Unspecified", max_length=32)
    eye_side: str = Field(default="Unspecified", max_length=40)
    symptoms: str = Field(default="", max_length=1000)
    predicted_grade: int = Field(default=0, ge=0, le=4)
    grade_name: Optional[str] = Field(default=None, max_length=80)
    confidence_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    clinical_summary: str = Field(default="", max_length=4000)
    citations: List[str] = Field(default_factory=list)
    risk_score: Optional[int] = Field(default=None, ge=0, le=100)
    risk_tier: Optional[str] = Field(default=None, max_length=80)
    safeguard_notes: List[str] = Field(default_factory=list)
    original_image_b64: Optional[str] = Field(default=None)
    gradcam_overlay_b64: Optional[str] = Field(default=None)


def _decode_b64_image(raw_b64: Optional[str]) -> Optional[Image.Image]:
    if not raw_b64 or not raw_b64.strip():
        return None
    payload = raw_b64.strip()
    if "," in payload and payload.startswith("data:"):
        payload = payload.split(",", 1)[1]
    try:
        raw_bytes = base64.b64decode(payload, validate=False)
        return Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    except Exception:
        return None


def _fallback_fundus_placeholder() -> Image.Image:
    return Image.new("RGB", (224, 224), color=(24, 28, 36))


def _pdf_response(pdf_bytes: bytes, filename: str) -> Response:
    safe_name = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in filename)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post(
    "/reports/pdf",
    summary="Compile an in-memory ReportLab clinical PDF triage certificate from screening payload",
)
def generate_adhoc_report_pdf(payload: AdHocReportPdfRequest) -> Response:
    grade = int(payload.predicted_grade)
    kb_entry = DR_KNOWLEDGE_BASE.get(grade, DR_KNOWLEDGE_BASE[0])
    resolved_label = payload.grade_name or kb_entry["name"]

    orig_img = _decode_b64_image(payload.original_image_b64) or _fallback_fundus_placeholder()
    xai_img = _decode_b64_image(payload.gradcam_overlay_b64) or orig_img

    summary_lines = [payload.clinical_summary.strip()] if payload.clinical_summary.strip() else []
    if payload.citations:
        summary_lines.append("Grounded Citations: " + ", ".join(f"[{c}]" for c in payload.citations))
    if not summary_lines:
        summary_lines.append(
            f"Automated screening classified scan as {resolved_label} (ICDR Grade {grade}). "
            f"Recommended triage window: {kb_entry['referral_window']}."
        )

    pdf_bytes = generate_pdf_report(
        patient_name=payload.patient_name,
        patient_id=payload.patient_id,
        patient_age=payload.patient_age,
        patient_gender=payload.patient_gender,
        symptoms=payload.symptoms or "None reported",
        prediction=resolved_label,
        confidence=float(payload.confidence_pct),
        insights="\n".join(summary_lines),
        original_image=orig_img,
        xai_overlay=xai_img,
        xai_method_name="Grad-CAM++ & Dual Vector RAG Evidence",
        grade_idx=grade,
        eye_side=payload.eye_side,
        triage_level=kb_entry["triage_level"],
        referral_window=kb_entry["referral_window"],
        risk_score=payload.risk_score,
        risk_tier=payload.risk_tier,
        safeguard_notes=payload.safeguard_notes or None,
    )
    filename = f"RetinaRAG_Report_{payload.analysis_id or payload.patient_id}.pdf"
    return _pdf_response(pdf_bytes, filename)


@router.get(
    "/analysis/{analysis_id}/report.pdf",
    summary="Download official ReportLab clinical PDF for an authorized persisted AI analysis",
)
def download_persisted_analysis_pdf(
    analysis_id: str,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> Response:
    svc = ScanPersistenceService(session=db, storage=_resolve_storage(request))
    try:
        detail = svc.get_analysis_by_identifier(actor=current_user, analysis_identifier=analysis_id)
    except ScreeningPersistenceError as exc:
        return _scan_error(exc)

    grade = int(detail.predicted_grade if detail.predicted_grade is not None else 0)
    kb_entry = DR_KNOWLEDGE_BASE.get(grade, DR_KNOWLEDGE_BASE[0])
    resolved_label = detail.predicted_label or kb_entry["name"]

    try:
        raw_scan_bytes, _ = svc.read_authorized_scan_image(actor=current_user, scan_id=detail.scan.scan_id)
        orig_img = Image.open(io.BytesIO(raw_scan_bytes)).convert("RGB")
    except Exception:
        orig_img = _fallback_fundus_placeholder()

    xai_img = orig_img
    overlay_art = next(
        (a for a in detail.artifacts if a.artifact_type == "gradcam_overlay"),
        None,
    )
    if overlay_art is not None:
        try:
            raw_overlay, _ = svc.read_authorized_artifact_bytes(
                actor=current_user,
                scan_id=detail.scan.scan_id,
                artifact_id=overlay_art.artifact_id,
            )
            xai_img = Image.open(io.BytesIO(raw_overlay)).convert("RGB")
        except Exception:
            xai_img = orig_img

    clinical_art = next(
        (a for a in detail.artifacts if a.artifact_type == "clinical_rag_metadata"),
        None,
    )
    insights_text = (
        f"AI Screening Grade: {resolved_label} (ICDR Grade {grade})\n"
        f"Recommended Triage: {kb_entry['triage_level']} — {kb_entry['referral_window']}"
    )
    if clinical_art and isinstance(clinical_art.metadata, dict):
        answer = str(clinical_art.metadata.get("answer") or clinical_art.metadata.get("summary") or "").strip()
        if answer:
            insights_text = answer

    safeguards: List[str] = list(detail.warnings or [])
    if (detail.confidence_percentage or 0.0) < 70.0 or grade >= 3:
        safeguards.append("HITL Ophthalmologist Verification Required (Low Confidence or VTDR).")

    pdf_bytes = generate_pdf_report(
        patient_name=detail.scan.patient_display_name,
        patient_id=detail.scan.patient_ref,
        patient_age="On Record",
        patient_gender="On Record",
        symptoms=f"Persisted Scan Ref: {detail.scan.scan_ref}",
        prediction=resolved_label,
        confidence=float(detail.confidence_percentage or 0.0),
        insights=insights_text,
        original_image=orig_img,
        xai_overlay=xai_img,
        xai_method_name="Grad-CAM++ & Dual Vector RAG Evidence",
        grade_idx=grade,
        eye_side=detail.scan.eye_side or "Unspecified",
        triage_level=kb_entry["triage_level"],
        referral_window=kb_entry["referral_window"],
        safeguard_notes=safeguards or None,
    )
    return _pdf_response(pdf_bytes, f"{detail.analysis_ref}_Clinical_Report.pdf")
