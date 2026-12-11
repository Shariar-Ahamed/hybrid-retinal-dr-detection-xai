# API Quick Reference — RetinaRAG Core Interfaces

This guide provides a concise reference to the programmatic Python interfaces, external LLM calls, and target REST endpoints across RetinaRAG.

For full schemas, payloads, and planned decoupled FastAPI contracts, see [`API_SPEC.md`](./API_SPEC.md).

---

## 1. Deep Learning Model API (`src/models/hybrid_model.py`)

```python
from src.models.hybrid_model import HybridDRPredictor

model = HybridDRPredictor(
    backbone="efficientnet_b0",  # 'efficientnet_b0' | 'densenet121' | 'resnet50'
    num_classes=5,
    pretrained=False,
    dropout_rate=0.4,
)
logits, emb_256d = model.forward_with_embedding(tensor_bchw)
# logits:   torch.Tensor [B, 5]
# emb_256d: torch.Tensor [B, 256] (L2-normalized unit vector)
```

---

## 2. Dual Vector DB & Clinical RAG API (`app/rag_engine.py`)

| Class / Function | Signature / Purpose |
| :--- | :--- |
| `RetinalVisualVectorDB.query_similar_cases` | `(embedding_256d, predicted_grade, probs, top_k=3) -> List[Dict]` — Returns Top-K verified `APTOS-REF-*` cases with similarity `%` and `grade_match`. |
| `ClinicalGuidelineRAGEngine.retrieve` | `(query, grade=None, top_k=4) -> List[Dict]` — Searches 12 guideline documents (`ICDR`, `ADA`, `PredictRx`) with grade boosting. |
| `ClinicalGuidelineRAGEngine.generate_clinical_explanation` | `(grade, grade_name, confidence, similar_cases, hba1c=None, diabetes_years=None, systolic_bp=None, symptoms="", top_k=4, gemini_api_key=None) -> Dict` |
| `ClinicalGuidelineRAGEngine.answer_clinician_question` | `(question, grade, grade_name, hba1c=None, systolic_bp=None, gemini_api_key=None) -> Dict` |
| `render_rag_visual_evidence_card` | `(similar_cases, retrieved_chunks, predicted_grade, grade_name, light_theme=False) -> PIL.Image.Image` |

---

## 3. Systemic Risk, Safeguards & PDF API (`app/knowledge_graph.py`, `app/report_generator.py`)

- `compute_systemic_risk_profile(grade, hba1c=None, diabetes_years=None, systolic_bp=None) -> Dict`
- `evaluate_clinical_safeguards(grade, confidence, model_weights_loaded) -> Dict`
- `render_knowledge_graph_svg(grade, risk_profile) -> str`
- `generate_pdf_report(..., original_image, xai_overlay, ...) -> bytes`

---

## 4. External Generative LLM Endpoint (`app/rag_engine.py`)

When an optional `GEMINI_API_KEY` is supplied:
- **Endpoint:** `POST https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}`
- **Config:** `temperature = 0.2`, `maxOutputTokens = 450`, `timeout = 8s`
- **Fallback:** Automatically falls back to the local deterministic clinical synthesizer on network/API errors or empty keys.

---

## 5. Planned Decoupled REST Surface (Vercel Frontend ↔ Hugging Face Backend)

| Method & Path | Purpose | Status |
| :--- | :--- | :--- |
| `GET /health` | Check loaded model checkpoints & vector DB backend (`FAISS` / `NumPy`) | Target FastAPI Spec |
| `POST /api/screen` | Run OOD gate, CNN-CBAM inference, Dual RAG, Knowledge Graph & Risk | Target FastAPI Spec |
| `POST /api/qa` | Standalone Clinical Guideline RAG Q&A + Knowledge Graph SVG | Target FastAPI Spec |
| `POST /api/report-pdf` | Compile and stream Zero-PHI ReportLab PDF (`application/pdf`) | Target FastAPI Spec |
