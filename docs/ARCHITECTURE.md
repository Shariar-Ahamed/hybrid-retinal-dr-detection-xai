# System Architecture — RetinaRAG (Hybrid Retinal DR Detection & Explainable RAG)

> **Domain:** HealthSphere AI · **Challenge:** PredictRx · **Primary Dataset:** Kaggle APTOS 2019 Blindness Detection

## 1. Architectural Overview

RetinaRAG is an end-to-end clinical decision support workstation designed for automated **5-Stage International Clinical Diabetic Retinopathy (ICDR)** grading, **Dual Vector Database Retrieval-Augmented Generation (RAG)**, **PredictRx Systemic Risk Stratification**, and **Zero-PHI PDF Reporting**.

Rather than relying solely on opaque CNN predictions or fragile pixel-saliency heatmaps, the system couples a **Hybrid CNN + CBAM Dual Attention** vision backbone with two complementary retrieval pillars and a deterministic clinical safeguard supervisor.

```mermaid
flowchart TD
    A["Raw Retinal Fundus Image (RGB)"] --> B{"Pre-Inference OOD & Quality Gate<br/>(Contrast, Foreground, R/B Ratio, Laplacian Blur)"}
    B -- "Invalid / Blurred / Monochrome" --> C["Block Inference & Alert Clinician"]
    B -- "Valid Fundus Scan" --> D["Retinal Preprocessing<br/>(Black-Border Crop + Ben Graham Normalization 224x224)"]
    D --> E["HybridDRPredictor Backbone<br/>(EfficientNet-B0 / DenseNet121 / ResNet50)"]

    subgraph CBAM ["Sequential CBAM Dual Attention"]
        E --> F1["Channel Attention (GAP + GMP + Shared MLP)"]
        F1 --> F2["Spatial Attention (Mean + Max + 7x7 Conv)"]
    end

    F2 --> G["Classification & Embedding Head<br/>(5-Stage ICDR Logits + 256-D L2-Normalized Vector)"]
    G --> H1["Visual Case Vector DB (RetinalVisualVectorDB)<br/>FAISS IndexFlatIP / NumPy Cosine -> Top-3 Reference Cases"]
    G --> H2["Clinical Guideline Vector DB (ClinicalGuidelineRAGEngine)<br/>TF-IDF + Grade Boost -> Top-K ICDR, ADA, AAO & PredictRx Docs"]
    H1 --> I["Clinical RAG Synthesizer<br/>(Offline Deterministic Engine or Optional Gemini 2.5 Flash)"]
    H2 --> I
    I --> J["PredictRx Knowledge Graph & HITL Safeguards<br/>(HbA1c, Duration, Systolic BP -> 0-99 Risk Score + SVG)"]
    I --> K["Zero-PHI In-Memory PDF Compiler<br/>(ReportLab Consultation Certificate)"]
```

---

## 2. Repository & Module Topology

| Module Path | Core Responsibility |
| :--- | :--- |
| [`src/models/hybrid_model.py`](../src/models/hybrid_model.py) | Implements `ChannelAttention`, `SpatialAttention`, and `HybridDRPredictor` with `forward_with_embedding()` returning `(logits, emb_norm)`. |
| [`src/preprocess.py`](../src/preprocess.py) | Implements `crop_fundus_borders()`, `apply_ben_graham_preprocessing()`, `apply_clahe_enhancement()`, and stratified 80/10/10 split builder (`generate_aptos2019_metadata()`). |
| [`src/train.py`](../src/train.py) | CLI training pipeline using `AdamW`, inverse-frequency class weights, `ReduceLROnPlateau` on validation QWK, and checkpointing to `models/best_dr_model_<backbone>.pth`. |
| [`app/rag_engine.py`](../app/rag_engine.py) | Implements `RetinalVisualVectorDB` (10 verified `APTOS-REF-*` prototypes), `ClinicalGuidelineRAGEngine` (12 clinical/PredictRx docs), and `render_rag_visual_evidence_card()`. |
| [`app/knowledge_graph.py`](../app/knowledge_graph.py) | Houses `DR_KNOWLEDGE_BASE` (Grades 0–4), `compute_systemic_risk_profile()`, `evaluate_clinical_safeguards()`, and `render_knowledge_graph_svg()`. |
| [`app/report_generator.py`](../app/report_generator.py) | Ephemeral RAM-only ReportLab PDF generator (`InMemoryImage`, `generate_pdf_report()`). |
| [`app/database.py`](../app/database.py) | Zero-PHI SQLAlchemy audit log manager (`ScreeningLog`, `DatabaseManager`) supporting `DATABASE_URL` PostgreSQL or automatic in-memory fallback. |
| [`app/app.py`](../app/app.py) | Custom dark-clinical Streamlit dashboard (includes Linux Bookworm `glib`/`gthread` preload hotfix, camera/file upload, interactive sliders, RAG explorer, and session log). |
| [`api_server.py`](../api_server.py) | Production FastAPI backend exposing `/health`, `/api/screen`, `/api/qa`, `/api/report-pdf`, and `/api/history` with CORS and model caching. |
| [`hf_api_entry.py`](../hf_api_entry.py) | Free Hugging Face Gradio + ZeroGPU entrypoint embedding all FastAPI routes via native `demo.launch(_app=custom_app)`. |
| [`frontend/`](../frontend/package.json) | Decoupled Pure React JS (Vite + `.jsx` + Tailwind CSS) clinical workstation deployed on Vercel (`https://hybrid-retinal-dr-detection-xai.vercel.app/`). |
| [`tests/`](../tests/test_framework.py) | 21 automated unit & integration tests across `test_framework.py` (11), `test_api_server.py` (5), and `test_hf_api_entry.py` (5). |

---

## 3. Deep Learning & Dual Vector DB Data Flow

1. **Input Safeguard (`validate_retinal_fundus`):** Computes grayscale standard deviation (`>= 12.0`), foreground illumination ratio (`> 15%`), RGB channel separation (`>= 8.0`), warm retinal spectrum (`r_mean >= b_mean * 1.05`), and Laplacian focus variance (`>= 4.0`).
2. **Preprocessing:** Removes black camera borders (`tol=7`), resizes to `224×224`, applies Gaussian background subtraction (`addWeighted(resized, 4, blurred, -4, 128)`), and normalizes with ImageNet mean/std.
3. **Dual Feature Output:** `HybridDRPredictor` passes features sequentially through `ChannelAttention(num_features)` and `SpatialAttention(kernel_size=7)`, global average pools, projects to `256-D` (`Linear -> BatchNorm1d -> ReLU`), outputs `emb_norm` (L2 unit vector) and `5-class` logits.
4. **Vector DB Retrieval:**
   - **Visual Store:** Combines class-posterior anchor (`0.82`) with normalized `256-D` embedding (`0.18`) and searches `FAISS IndexFlatIP` (or NumPy dot product fallback) across `REFERENCE_RETINAL_CASES`.
   - **Guideline Store:** Encodes clinician query and patient risk triggers (high HbA1c, hypertension, referable DR) with `TfidfVectorizer(ngram_range=(1, 2))`, boosts matching `grade_tags` (`+0.35`) and exact `ICDR-G<grade>` (`+0.25`), and retrieves Top-K chunks.
5. **Decoupled Production Architecture (Live):** The production system runs decoupled across **Vercel (`frontend/`: Pure React JS + Vite + Tailwind CSS at `https://hybrid-retinal-dr-detection-xai.vercel.app/`)** and **Hugging Face Spaces (`shariar-ahamed/retinarag-api`: Free Gradio-mounted FastAPI + ZeroGPU at `https://shariar-ahamed-retinarag-api.hf.space`)**, preserving standalone Streamlit Cloud support (`app/app.py`).

---

## 4. Empirical Hold-Out Benchmarks (APTOS 2019 — 366 Val Images)

| Hybrid Architecture | Parameters | Embedding Dim | Hold-Out Val QWK | Val Accuracy | Macro F1 | Best Epoch |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Hybrid EfficientNet-B0 + CBAM** | ~4.0M | `256-D L2` | **0.8766** | **80.87%** | **0.6880** | Epoch 16 / 20 |
| **Hybrid DenseNet121 + CBAM** | ~7.0M | `256-D L2` | **0.8727** | **78.14%** | **0.6281** | Early Stop 17 |
| **Hybrid ResNet50 + CBAM** | ~23.5M | `256-D L2` | **0.8588** | **74.86%** | **0.5814** | Early Stop 15 |
