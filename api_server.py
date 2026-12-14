# -*- coding: utf-8 -*-
"""
FastAPI Inference & RAG Backend — RetinaRAG Clinical Workstation
Designed for Hugging Face Spaces (Docker SDK, Port 7860, 16 GB RAM) and
consumed by decoupled web frontends (Next.js / React on Vercel).
"""
from contextlib import asynccontextmanager
import base64
import io
import os
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
try:
    cv2.ocl.setUseOpenCL(False)
except Exception:
    pass
import numpy as np
from PIL import Image
import torch
from torchvision import transforms
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.models.hybrid_model import HybridDRPredictor
from src.preprocess import apply_ben_graham_preprocessing
from app.rag_engine import (
    CLINICAL_GUIDELINE_CORPUS,
    FAISS_AVAILABLE,
    REFERENCE_RETINAL_CASES,
    ClinicalGuidelineRAGEngine,
    RetinalVisualVectorDB,
    render_rag_visual_evidence_card,
)
from app.knowledge_graph import (
    DR_KNOWLEDGE_BASE,
    compute_systemic_risk_profile,
    evaluate_clinical_safeguards,
    render_knowledge_graph_svg,
)
from app.report_generator import generate_pdf_report
from app.database import DatabaseManager

# ----------------- CONSTANTS & SINGLETONS -----------------
VISUAL_VDB = RetinalVisualVectorDB(embedding_dim=256)
CLINICAL_RAG = ClinicalGuidelineRAGEngine()
DB_MANAGER = DatabaseManager()
MODEL_CACHE: Dict[str, Tuple[HybridDRPredictor, bool]] = {}
MODEL_LOCK = threading.Lock()
_IS_ZEROGPU = (
    os.environ.get("SPACES_ZERO_GPU", "").lower() in ("1", "true")
    or "spaces" in sys.modules
)
DEVICE = (
    torch.device("cpu")
    if _IS_ZEROGPU
    else torch.device("cuda" if torch.cuda.is_available() else "cpu")
)

INFERENCE_TRANSFORM = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])

BACKBONE_ALIASES = {
    "efficientnet_b0": "efficientnet_b0",
    "efficientnet-b0 (hybrid cbam)": "efficientnet_b0",
    "densenet121": "densenet121",
    "densenet121 (hybrid cbam)": "densenet121",
    "resnet50": "resnet50",
    "resnet50 (hybrid cbam)": "resnet50",
}

RAG_MODE_ALIASES = {
    "dual": "dual",
    "dual vector db rag (case similarity + clinical guidelines)": "dual",
    "guidelines": "guidelines",
    "clinical guideline & medication safeguard rag": "guidelines",
    "visual": "visual",
    "visual case-based vector retrieval (top-3 reference cases)": "visual",
}

BENCHMARK_METRICS = [
    {
        "backbone": "efficientnet_b0",
        "label": "Hybrid EfficientNet-B0 + CBAM",
        "params": "~4.0M",
        "embedding_dim": 256,
        "val_qwk": 0.8766,
        "val_accuracy": 80.87,
        "macro_f1": 0.6880,
        "best_epoch": "Epoch 16 / 20",
        "tier": "Top Performer (Edge / Primary Care)",
    },
    {
        "backbone": "densenet121",
        "label": "Hybrid DenseNet121 + CBAM",
        "params": "~7.0M",
        "embedding_dim": 256,
        "val_qwk": 0.8727,
        "val_accuracy": 78.14,
        "macro_f1": 0.6281,
        "best_epoch": "Early Stop 17",
        "tier": "Runner-Up (Hospital Workstation)",
    },
    {
        "backbone": "resnet50",
        "label": "Hybrid ResNet50 + CBAM",
        "params": "~23.5M",
        "embedding_dim": 256,
        "val_qwk": 0.8588,
        "val_accuracy": 74.86,
        "macro_f1": 0.5814,
        "best_epoch": "Early Stop 15",
        "tier": "Verified Baseline (Secondary Audit)",
    },
]


def _resolve_backbone(raw_backbone: str) -> str:
    key = BACKBONE_ALIASES.get(raw_backbone.strip().lower())
    if not key:
        raise HTTPException(
            status_code=400,
            detail="Unsupported backbone. Choose from: efficientnet_b0, densenet121, resnet50.",
        )
    return key


def _resolve_rag_mode(raw_mode: str) -> str:
    return RAG_MODE_ALIASES.get(raw_mode.strip().lower(), "dual")


def get_model(backbone_key: str) -> Tuple[HybridDRPredictor, bool]:
    """Loads and caches a trained HybridDRPredictor checkpoint thread-safely."""
    if backbone_key in MODEL_CACHE:
        return MODEL_CACHE[backbone_key]

    with MODEL_LOCK:
        if backbone_key in MODEL_CACHE:
            return MODEL_CACHE[backbone_key]

        weights_path = ROOT_DIR / "models" / f"best_dr_model_{backbone_key}.pth"
        loaded = False
        if weights_path.exists():
            model = HybridDRPredictor(backbone=backbone_key, num_classes=5, pretrained=False)
            try:
                model.load_state_dict(torch.load(weights_path, map_location=DEVICE))
                loaded = True
            except Exception:
                model = HybridDRPredictor(backbone=backbone_key, num_classes=5, pretrained=True)
        else:
            model = HybridDRPredictor(backbone=backbone_key, num_classes=5, pretrained=True)

        model = model.to(DEVICE)
        model.eval()
        MODEL_CACHE[backbone_key] = (model, loaded)
        return model, loaded


def validate_retinal_fundus(image: Image.Image) -> Tuple[bool, str, Dict[str, float]]:
    """Pre-inference Out-of-Distribution (OOD) and focus sharpness gate."""
    img_rgb = np.array(image.convert("RGB"))
    resized = cv2.resize(img_rgb, (224, 224))
    gray = cv2.cvtColor(resized, cv2.COLOR_RGB2GRAY)

    img_std = float(np.std(gray))
    if img_std < 12.0:
        return False, "Image contrast is too flat to be a clinical retinal fundus photograph.", {}

    fg_mask = gray > 15
    fg_ratio = float(np.mean(fg_mask))
    if fg_ratio < 0.15:
        return False, "Image is predominantly dark/underexposed — retinal field not detected.", {}

    fg_pixels = resized[fg_mask]
    r_mean = float(np.mean(fg_pixels[:, 0]))
    b_mean = float(np.mean(fg_pixels[:, 2]))

    channel_diff = float(
        np.mean(np.abs(fg_pixels[:, 0].astype(np.float32) - fg_pixels[:, 1].astype(np.float32)))
        + np.mean(np.abs(fg_pixels[:, 0].astype(np.float32) - fg_pixels[:, 2].astype(np.float32)))
    )
    if channel_diff < 8.0:
        return False, "Grayscale / monochrome image detected. Please upload a color RGB retinal fundus photograph.", {}

    if r_mean < b_mean * 1.05:
        return False, "Color profile does not match a retinal fundus photograph (expected warm red/orange retinal spectrum).", {}

    lap_var = float(cv2.Laplacian(resized[:, :, 1], cv2.CV_64F).var())
    if lap_var < 4.0:
        return False, "Image appears severely blurred or out of focus. Please upload a sharper fundus scan.", {}

    rb_ratio = float(r_mean / (b_mean + 1e-5))
    metrics = {
        "std": round(img_std, 1),
        "fg_ratio": round(fg_ratio * 100.0, 1),
        "lap_var": round(lap_var, 1),
        "r_b_ratio": round(rb_ratio, 2),
    }
    return True, "Valid color retinal fundus photograph verified.", metrics


def _pil_to_base64_png(image: Image.Image) -> str:
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="PNG")
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _optional_float(val: Optional[float]) -> Optional[float]:
    return val if val is not None and val > 0 else None


def _run_core_screening(
    image: Image.Image,
    backbone_key: str,
    use_ben_graham: bool,
    rag_mode: str,
    top_k: int,
    hba1c: Optional[float],
    diabetes_years: Optional[float],
    systolic_bp: Optional[float],
    symptoms: str,
    gemini_api_key: Optional[str],
) -> Dict[str, Any]:
    """Executes model inference, dual RAG retrieval, risk stratification, and safeguard evaluation."""
    model, weights_loaded = get_model(backbone_key)
    ben_graham_preview = apply_ben_graham_preprocessing(image, img_size=224)
    processed = ben_graham_preview if use_ben_graham else image.resize((224, 224))
    input_tensor = INFERENCE_TRANSFORM(processed).unsqueeze(0).to(DEVICE)

    with torch.no_grad():
        logits, emb_256d = model.forward_with_embedding(input_tensor)
        probs = torch.softmax(logits, dim=1).squeeze(0).cpu().tolist()
        grade_idx = int(torch.argmax(logits, dim=1).item())
        confidence = float(probs[grade_idx] * 100.0)
        emb_np = emb_256d.squeeze(0).cpu().numpy()

    grade_info = DR_KNOWLEDGE_BASE[grade_idx]
    grade_name = grade_info["name"]

    similar_cases = VISUAL_VDB.query_similar_cases(
        embedding_256d=emb_np,
        predicted_grade=grade_idx,
        probs=probs,
        top_k=3,
    )
    rag_result = CLINICAL_RAG.generate_clinical_explanation(
        grade=grade_idx,
        grade_name=grade_name,
        confidence=confidence,
        similar_cases=similar_cases,
        hba1c=_optional_float(hba1c),
        diabetes_years=_optional_float(diabetes_years),
        systolic_bp=_optional_float(systolic_bp),
        symptoms=symptoms or "",
        top_k=max(2, min(5, int(top_k))),
        gemini_api_key=gemini_api_key or None,
    )

    if rag_mode == "visual":
        top_case = similar_cases[0]
        rag_result["explanation_html"] = (
            f"• <b>Visual Case Vector Match:</b> Nearest verified case <b>{top_case['case_id']}</b> "
            f"({top_case['similarity_pct']}% match, verified {top_case['grade_name']}: "
            f"<i>{top_case['lesion_summary']}</i>).<br>"
            f"• <b>Observed Clinical Outcome:</b> {top_case['clinical_outcome']}."
        )
    elif rag_mode == "guidelines":
        c0 = rag_result["retrieved_chunks"][0]
        med_chunks = [c for c in rag_result["retrieved_chunks"] if "MED" in c["doc_id"] or "CV" in c["doc_id"]]
        c1 = med_chunks[0] if med_chunks else rag_result["retrieved_chunks"][min(1, len(rag_result["retrieved_chunks"]) - 1)]
        rag_result["explanation_html"] = (
            f"• <b>Primary Clinical Guideline [{c0['doc_id']}]:</b> {c0['content']}<br>"
            f"• <b>PredictRx Pharmacovigilance Safeguard [{c1['doc_id']}]:</b> {c1['content']}"
        )

    risk_profile = compute_systemic_risk_profile(
        grade=grade_idx,
        hba1c=_optional_float(hba1c),
        diabetes_years=_optional_float(diabetes_years),
        systolic_bp=_optional_float(systolic_bp),
    )
    safeguards = evaluate_clinical_safeguards(
        grade=grade_idx,
        confidence=confidence,
        model_weights_loaded=weights_loaded,
    )
    knowledge_graph_svg = render_knowledge_graph_svg(grade_idx, risk_profile)

    return {
        "image": image,
        "ben_graham_preview": ben_graham_preview,
        "backbone_key": backbone_key,
        "weights_loaded": weights_loaded,
        "grade_idx": grade_idx,
        "grade_name": grade_name,
        "grade_info": grade_info,
        "confidence": confidence,
        "probs": probs,
        "similar_cases": similar_cases,
        "rag_result": rag_result,
        "rag_mode": rag_mode,
        "risk_profile": risk_profile,
        "safeguards": safeguards,
        "knowledge_graph_svg": knowledge_graph_svg,
    }


async def _read_uploaded_image(upload: UploadFile) -> Image.Image:
    raw_bytes = await upload.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    try:
        return Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid image format: {exc}") from exc


# ----------------- FASTAPI LIFESPAN & APP -----------------
@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Preload top-performing lightweight backbone for low-latency first screen
    get_model("efficientnet_b0")
    yield


app = FastAPI(
    title="RetinaRAG Clinical AI API",
    description=(
        "FastAPI Inference, Dual Vector DB RAG, PredictRx Systemic Risk & Zero-PHI PDF Backend "
        "for Diabetic Retinopathy Screening."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

allowed_origins_env = os.environ.get("ALLOWED_ORIGINS", "*").strip()
allowed_origins = [o.strip() for o in allowed_origins_env.split(",") if o.strip()] if allowed_origins_env != "*" else ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class QARequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    grade: int = Field(2, ge=0, le=4)
    hba1c: Optional[float] = Field(8.5, ge=0.0, le=20.0)
    diabetes_years: Optional[float] = Field(10.0, ge=0.0, le=80.0)
    systolic_bp: Optional[float] = Field(145.0, ge=50.0, le=260.0)
    gemini_api_key: Optional[str] = None


@app.get("/health")
def health_check() -> Dict[str, Any]:
    return {
        "status": "ok",
        "device": str(DEVICE),
        "vector_db_backend": CLINICAL_RAG.backend_name,
        "faiss_available": FAISS_AVAILABLE,
        "database_backend": DB_MANAGER.backend_name,
        "database_persistent": DB_MANAGER.enabled,
        "cached_backbones": list(MODEL_CACHE.keys()),
        "reference_cases_count": len(REFERENCE_RETINAL_CASES),
        "guideline_docs_count": len(CLINICAL_GUIDELINE_CORPUS),
        "benchmarks": BENCHMARK_METRICS,
    }


@app.get("/api/history")
def get_screening_history(limit: int = 25) -> Dict[str, Any]:
    return DB_MANAGER.get_recent_logs(limit=limit)


@app.delete("/api/history")
def clear_screening_history() -> Dict[str, Any]:
    deleted = DB_MANAGER.clear_logs()
    return {"deleted": deleted, "database_backend": DB_MANAGER.backend_name}


@app.post("/api/screen")
async def screen_retinal_fundus(
    image: UploadFile = File(...),
    backbone: str = Form("efficientnet_b0"),
    use_ben_graham: bool = Form(True),
    rag_mode: str = Form("dual"),
    top_k: int = Form(3),
    patient_id: str = Form("DR-2041"),
    eye_side: str = Form("Right Eye (OD)"),
    hba1c: Optional[float] = Form(7.5),
    diabetes_years: Optional[float] = Form(5.0),
    systolic_bp: Optional[float] = Form(130.0),
    symptoms: str = Form(""),
    gemini_api_key: Optional[str] = Form(None),
):
    pil_image = await _read_uploaded_image(image)
    is_valid, ood_msg, quality_metrics = validate_retinal_fundus(pil_image)
    if not is_valid:
        return JSONResponse(
            status_code=422,
            content={
                "ood_passed": False,
                "error": "OOD_BLOCKED",
                "detail": ood_msg,
            },
        )

    backbone_key = _resolve_backbone(backbone)
    resolved_rag_mode = _resolve_rag_mode(rag_mode)

    result = _run_core_screening(
        image=pil_image,
        backbone_key=backbone_key,
        use_ben_graham=use_ben_graham,
        rag_mode=resolved_rag_mode,
        top_k=top_k,
        hba1c=hba1c,
        diabetes_years=diabetes_years,
        systolic_bp=systolic_bp,
        symptoms=symptoms,
        gemini_api_key=gemini_api_key,
    )

    grade_info = result["grade_info"]
    probs_breakdown = [
        {
            "grade": g,
            "name": DR_KNOWLEDGE_BASE[g]["name"],
            "probability_pct": round(float(result["probs"][g] * 100.0), 2),
            "color": DR_KNOWLEDGE_BASE[g]["color"],
        }
        for g in range(5)
    ]

    # Provide preview pair for interactive Original vs Ben Graham split-slider
    orig_preview_224 = pil_image.resize((448, 448))
    ben_preview_448 = result["ben_graham_preview"].resize((448, 448))

    # Persist de-identified Zero-PHI screening log (PostgreSQL or in-memory fallback)
    log_entry = DB_MANAGER.log_screening(
        case_ref=patient_id,
        eye_side=eye_side,
        backbone=backbone_key,
        rag_mode=resolved_rag_mode,
        predicted_grade=result["grade_idx"],
        grade_name=result["grade_name"],
        confidence_pct=round(result["confidence"], 2),
        risk_score=result["risk_profile"]["risk_score"],
        risk_tier=result["risk_profile"]["risk_tier"],
        hitl_required=result["safeguards"]["escalation_required"],
        citations=result["rag_result"]["citations"],
    )

    return {
        "ood_passed": True,
        "log_entry": log_entry,
        "quality_metrics": quality_metrics,
        "backbone": backbone_key,
        "weights_loaded": result["weights_loaded"],
        "rag_mode": resolved_rag_mode,
        "previews": {
            "original_b64": _pil_to_base64_png(orig_preview_224),
            "ben_graham_b64": _pil_to_base64_png(ben_preview_448),
        },
        "prediction": {
            "grade_idx": result["grade_idx"],
            "grade_code": grade_info["grade_code"],
            "grade_name": result["grade_name"],
            "confidence_pct": round(result["confidence"], 2),
            "triage_level": grade_info["triage_level"],
            "triage_priority": grade_info["triage_priority"],
            "referral_window": grade_info["referral_window"],
            "referable_dr": grade_info["referable_dr"],
            "vtdr": grade_info["vtdr"],
            "color": grade_info["color"],
            "biomarkers": grade_info["biomarkers"],
            "clinical_actions": grade_info["clinical_actions"],
            "medication_safeguards": grade_info["medication_safeguards"],
            "probabilities": probs_breakdown,
        },
        "rag": {
            "similar_cases": result["similar_cases"] if resolved_rag_mode != "guidelines" else result["similar_cases"][:1],
            "retrieved_chunks": result["rag_result"]["retrieved_chunks"] if resolved_rag_mode != "visual" else [],
            "explanation_html": result["rag_result"]["explanation_html"],
            "citations": result["rag_result"]["citations"],
            "generator_mode": result["rag_result"]["generator_mode"],
        },
        "risk_profile": result["risk_profile"],
        "safeguards": result["safeguards"],
        "knowledge_graph_svg": result["knowledge_graph_svg"],
    }


@app.post("/api/qa")
def query_clinical_rag(payload: QARequest) -> Dict[str, Any]:
    grade_name = DR_KNOWLEDGE_BASE[payload.grade]["name"]
    qa_result = CLINICAL_RAG.answer_clinician_question(
        question=payload.question,
        grade=payload.grade,
        grade_name=grade_name,
        hba1c=_optional_float(payload.hba1c),
        systolic_bp=_optional_float(payload.systolic_bp),
        gemini_api_key=payload.gemini_api_key or None,
    )
    risk_profile = compute_systemic_risk_profile(
        grade=payload.grade,
        hba1c=_optional_float(payload.hba1c),
        diabetes_years=_optional_float(payload.diabetes_years),
        systolic_bp=_optional_float(payload.systolic_bp),
    )
    return {
        "grade": payload.grade,
        "grade_name": grade_name,
        "answer": qa_result["answer"],
        "chunks": qa_result["chunks"],
        "mode": qa_result["mode"],
        "risk_profile": risk_profile,
        "knowledge_graph_svg": render_knowledge_graph_svg(payload.grade, risk_profile),
    }


@app.post("/api/report-pdf")
async def export_clinical_pdf(
    image: UploadFile = File(...),
    backbone: str = Form("efficientnet_b0"),
    use_ben_graham: bool = Form(True),
    rag_mode: str = Form("dual"),
    top_k: int = Form(3),
    patient_name: str = Form("Anonymous"),
    patient_id: str = Form("N/A"),
    patient_age: str = Form("N/A"),
    patient_gender: str = Form("Male"),
    eye_side: str = Form("Right Eye (OD)"),
    hba1c: Optional[float] = Form(7.5),
    diabetes_years: Optional[float] = Form(5.0),
    systolic_bp: Optional[float] = Form(130.0),
    symptoms: str = Form(""),
    gemini_api_key: Optional[str] = Form(None),
):
    pil_image = await _read_uploaded_image(image)
    is_valid, ood_msg, _ = validate_retinal_fundus(pil_image)
    if not is_valid:
        raise HTTPException(status_code=422, detail=ood_msg)

    backbone_key = _resolve_backbone(backbone)
    resolved_rag_mode = _resolve_rag_mode(rag_mode)

    result = _run_core_screening(
        image=pil_image,
        backbone_key=backbone_key,
        use_ben_graham=use_ben_graham,
        rag_mode=resolved_rag_mode,
        top_k=top_k,
        hba1c=hba1c,
        diabetes_years=diabetes_years,
        systolic_bp=systolic_bp,
        symptoms=symptoms,
        gemini_api_key=gemini_api_key,
    )

    try:
        pdf_evidence_card = render_rag_visual_evidence_card(
            similar_cases=result["similar_cases"],
            retrieved_chunks=result["rag_result"]["retrieved_chunks"],
            predicted_grade=result["grade_idx"],
            grade_name=result["grade_name"],
            light_theme=True,
        )
    except Exception:
        pdf_evidence_card = None

    rag_label_map = {
        "dual": "Dual Vector DB RAG (Visual Cases + Clinical Guidelines)",
        "guidelines": "Clinical Guideline & Medication Safeguard RAG",
        "visual": "Visual Case-Based Vector Retrieval",
    }

    pdf_bytes = generate_pdf_report(
        patient_name=patient_name or "Anonymous",
        patient_id=patient_id or "N/A",
        patient_age=patient_age or "N/A",
        patient_gender=patient_gender or "Male",
        symptoms=symptoms or "",
        prediction=result["grade_name"],
        confidence=result["confidence"],
        insights=result["rag_result"]["explanation_html"],
        original_image=pil_image,
        xai_overlay=pdf_evidence_card,
        xai_method_name=rag_label_map.get(resolved_rag_mode, "Dual Vector DB & Clinical RAG"),
        grade_idx=result["grade_idx"],
        eye_side=eye_side or "Right Eye (OD)",
        triage_level=result["grade_info"]["triage_level"],
        referral_window=result["grade_info"]["referral_window"],
        risk_score=result["risk_profile"]["risk_score"],
        risk_tier=result["risk_profile"]["risk_tier"],
        safeguard_notes=result["safeguards"]["alerts"],
    )

    safe_case = "".join(ch for ch in (patient_id or "Case") if ch.isalnum() or ch in ("-", "_")) or "Case"
    filename = f"RetinaRAG_Report_{safe_case}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "7860"))
    uvicorn.run("api_server:app", host="0.0.0.0", port=port, reload=False)
