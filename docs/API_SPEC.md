# Formal API Specification — RetinaRAG Internal Modules & Decoupled REST Contract

This specification defines exact data contracts across the **implemented Python pipeline** (`src/`, `app/`) and the **target FastAPI microservice contract** planned for decoupled **Vercel (Frontend) + Hugging Face Spaces (Backend)** deployment.

---

## Part A: Implemented Python Pipeline Contracts

### 1. Pre-Inference Fundus OOD Gate (`validate_retinal_fundus`)
- **Input:** `PIL.Image.Image` (converted to RGB, resized to `224x224`)
- **Thresholds:**
  - Grayscale std `>= 12.0`
  - Foreground mask (`gray > 15`) ratio `>= 0.15`
  - RGB channel separation (`mean(|R-G|) + mean(|R-B|)`) `>= 8.0`
  - Red/Blue dominance `r_mean >= b_mean * 1.05`
  - Laplacian green-channel variance `>= 4.0`
- **Output Tuple:** `(is_valid: bool, message: str, metrics: {"std": float, "fg_ratio": float, "lap_var": float, "r_b_ratio": float})`

### 2. Model Inference (`HybridDRPredictor.forward_with_embedding`)
- **Input Tensor:** `float32` `[B, 3, 224, 224]`, ImageNet-normalized (`mean=[0.485, 0.456, 0.406]`, `std=[0.229, 0.224, 0.225]`)
- **Outputs:**
  - `logits`: `[B, 5]` unnormalized scores for ICDR Grades `0..4`
  - `emb_norm`: `[B, 256]` L2-normalized embedding (`||emb_norm||_2 = 1.0`)

### 3. Visual Case Retrieval (`RetinalVisualVectorDB.query_similar_cases`)
- **Similarity Vector:** `query_vec = normalize(0.82 * posterior_anchor + 0.18 * emb_256d)`
- **Return Item Schema:**
```json
{
  "rank": 1,
  "case_id": "APTOS-REF-305",
  "grade": 3,
  "grade_name": "Severe NPDR",
  "verified_by": "Senior Vitreoretinal Grader (VTDR — 4-2-1 Rule)",
  "lesion_summary": "4-quadrant diffuse hemorrhages (>20/quadrant) + venous beading",
  "clinical_outcome": "Urgent 2-week retina referral; close PRP/anti-VEGF evaluation",
  "cosine_similarity": 0.8912,
  "similarity_pct": 92.8,
  "grade_match": true
}
```

### 4. Clinical Guideline Retrieval (`ClinicalGuidelineRAGEngine.generate_clinical_explanation`)
- **Ranking Score:** `cosine(query_tfidf, doc_tfidf) + (0.35 if grade in grade_tags) + (0.25 if doc_id == f"ICDR-G{grade}")`
- **Return Schema:**
```json
{
  "query": "ICDR Grade 2 Moderate NPDR triage referral protocol biomarkers ...",
  "retrieved_chunks": [
    {
      "doc_id": "ICDR-G2",
      "title": "ICDR Grade 2 — Moderate Non-Proliferative Diabetic Retinopathy (Referable DR)",
      "source": "ICDR & ETDRS Clinical Triage Protocol",
      "grade_tags": [2],
      "category": "Referable DR Triage",
      "content": "...",
      "rank": 1,
      "relevance_score": 0.942
    }
  ],
  "explanation_html": "• <b>Case-Based Vector Match:</b> ...",
  "generator_mode": "Grounded Clinical RAG Synthesizer (FAISS IndexFlatIP)",
  "citations": ["ICDR-G2", "PREDICTRX-MED-02", "PREDICTRX-RENAL-01"]
}
```

### 5. Systemic Risk & Safeguards (`app/knowledge_graph.py`)
- **Base Scores by Grade:** `{0: 12, 1: 28, 2: 52, 3: 74, 4: 88}`
- **Modifiers:**
  - `HbA1c >= 9.0` (`+10`) or `>= 7.5` (`+5`)
  - `diabetes_years >= 15` (`+6`) or `>= 10` (`+3`)
  - `systolic_bp >= 160` (`+8`) or `>= 140` (`+4`)
  - Clamped at max `99`
- **HITL Escalation Conditions:** `not model_weights_loaded` OR `confidence < 70.0` OR `grade >= 3`.

---

## Part B: FastAPI Microservice Specification (Production Vercel + Hugging Face API)

> **Status:** **Live & Deployed.** Served by [`api_server.py`](../api_server.py) and [`hf_api_entry.py`](../hf_api_entry.py) at `https://shariar-ahamed-retinarag-api.hf.space` (`https://shariar-ahamed-retinarag-api.hf.space/docs`) and consumed by the Pure React JS + Vite UI (`frontend/`) on Vercel (`https://hybrid-retinal-dr-detection-xai.vercel.app/`). Also includes `GET /health`, `GET /api/history`, and `DELETE /api/history`.

### `POST /api/screen`
- **Content-Type:** `multipart/form-data`
- **Form Fields:**
  - `image` (`file`, required): PNG/JPG retinal fundus photograph
  - `backbone` (`string`, default `"efficientnet_b0"`): `efficientnet_b0 | densenet121 | resnet50`
  - `use_ben_graham` (`boolean`, default `true`)
  - `top_k` (`integer`, `2..5`, default `3`)
  - `hba1c` (`float`, optional), `diabetes_years` (`integer`, optional), `systolic_bp` (`integer`, optional)
  - `symptoms` (`string`, optional), `gemini_api_key` (`string`, optional, header or form)
- **200 OK Response:**
```json
{
  "ood_passed": true,
  "quality_metrics": { "lap_var": 42.1, "r_b_ratio": 2.35 },
  "prediction": {
    "grade_idx": 2,
    "grade_name": "Moderate NPDR",
    "confidence_pct": 88.45,
    "triage_priority": "Moderate-High Priority",
    "referral_window": "Within 3–6 Months (Ophthalmologist Referral)",
    "probabilities": [0.021, 0.054, 0.8845, 0.035, 0.0055]
  },
  "rag": {
    "similar_cases": [],
    "retrieved_chunks": [],
    "explanation_html": "...",
    "citations": ["ICDR-G2", "PREDICTRX-MED-02"],
    "generator_mode": "Grounded Clinical RAG Synthesizer"
  },
  "risk_profile": {
    "risk_score": 61,
    "risk_tier": "Elevated Microvascular & CV Risk",
    "active_modifiers": ["Suboptimal glycemic control (HbA1c 7.5%)"]
  },
  "safeguards": {
    "escalation_required": false,
    "status_label": "Safeguards Verified",
    "alerts": []
  },
  "knowledge_graph_svg": "<svg ...>...</svg>"
}
```
- **422 Unprocessable Entity (OOD Blocked):** Returns `{"ood_passed": false, "error": "OOD_BLOCKED", "detail": "<reason>"}`.

### `POST /api/qa`
- **Content-Type:** `application/json`
- **Request:** `{"question": "...", "grade": 2, "hba1c": 8.5, "diabetes_years": 10, "systolic_bp": 145}`
- **Response:** Returns `answer`, `chunks`, `mode`, and `knowledge_graph_svg`.

### `POST /api/report-pdf`
- **Content-Type:** `multipart/form-data`
- **Response:** Binary stream `application/pdf` generated in-memory via `generate_pdf_report()`.
