# Prompt 07 — Final Implementation Report: Clinical RAG Upgrade & Evidence-Based Retrieval System

## A. Existing RAG Audit

Inspection of the legacy repository modules confirmed the following pre-upgrade baseline:
- `app/rag_engine.py` (`ClinicalGuidelineRAGEngine`): Indexed `CLINICAL_GUIDELINE_CORPUS` (12 short hardcoded dictionaries in Python) using scikit-learn `TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)` plus `FAISS IndexFlatIP` / NumPy cosine search, with optional `gemini-2.5-flash` REST synthesis (`_call_gemini_api`), and `RetinalVisualVectorDB` in the same file.
- `app/knowledge_graph.py`: Contained static `DR_KNOWLEDGE_BASE` entries (`ICDR Grade 0..4`), heuristic `compute_systemic_risk_profile`, `evaluate_clinical_safeguards`, and SVG rendering.
- **Missing capabilities verified during audit:**
  1. No real PDF or full-text clinical guideline ingestion pipeline.
  2. No dense semantic neural embeddings (only TF-IDF n-grams).
  3. No BM25 lexical retrieval or Reciprocal Rank Fusion (RRF).
  4. No verifiable chunk-level citation validation or excerpt tracing.
  5. No evidence-sufficiency scoring or out-of-domain abstention mechanism.
  6. No FastAPI schema or endpoint for Clinical RAG.

Both legacy files (`app/rag_engine.py`, `app/knowledge_graph.py`) were preserved untouched; the upgraded Clinical RAG subsystem was built cleanly inside `backend/app/`.

---

## B. Knowledge Sources

All ingested sources were downloaded and inspected directly into `backend/data/clinical_guidelines/` with verified hashes and provenance recorded in `backend/data/clinical_guidelines/sources_manifest.json`:

1. **`who-dr-screening-2020`** (`who_dr_screening_short_guide_2020.pdf`, 104 pages)
   - Title: *Diabetic retinopathy screening: a short guide. Increase effectiveness, maximize benefits and minimize harm*
   - Organization: World Health Organization (WHO Regional Office for Europe)
   - Year: `2020` | License: `CC BY-NC-SA 3.0 IGO (ISBN 9789289055321)`
   - Source: `https://iris.who.int/handle/10665/336660`
2. **`ico-vision2020-dr-2015`** (`ico_guidelines_diabetic_eye_care_india_2015.pdf`, 40 pages)
   - Title: *Guidelines for Diabetic Eye Care in India (Adapted from ICO Guidelines for Diabetic Eye Care)*
   - Organization: VISION 2020: The Right to Sight - INDIA (Adapted from International Council of Ophthalmology)
   - Year: `2015` | License: `For non-commercial use`
   - Source: `https://www.iapb.org/wp-content/uploads/2020/10/ICO-Guidelines-for-Diabetic-Eye-Care-Adapted-to-India_VISION-2020-India.pdf`
3. **`idf-t2d-primary-care-2017`** (`idf_t2d_clinical_practice_recommendations_2017.pdf`, 43 pages)
   - Title: *IDF Clinical Practice Recommendations for managing Type 2 Diabetes in Primary Care*
   - Organization: International Diabetes Federation (IDF)
   - Year: `2017` | License: `Copyright International Diabetes Federation 2017 (ISBN 978-2-930229-85-0)`
   - Source: `https://idf.org/media/uploads/2023/05/attachments-63.pdf`
4. **`pmc13796966-dr-review-2026`** (`pmc13796966_dr_clinical_review_2026.txt`, 153,285 chars)
   - Title: *Diabetic retinopathy: epidemiology, risk factors, mechanisms, clinical features, diagnosis and management*
   - Organization: *Signal Transduction and Targeted Therapy* (`PMC13796966`, DOI: `10.1038/s41392-026-03087-4`)
   - Year: `2026` | License: `CC BY 4.0 Open Access (Springer Nature)`
   - Source: `https://pmc.ncbi.nlm.nih.gov/articles/PMC13796966/`

**Unavailable Sources Reported Transparently:**
- **AAO Preferred Practice Pattern® (PPP)**: Direct PDF access on `aao.org` requires member login (`secure.aao.org/aao/Login`) and was not scraped or fabricated.
- **Standalone 2017 Global ICO Guidelines PDF** on `icoph.org`: Direct PDF path returned HTTP `404`; the official 2015 VISION 2020 India adaptation of the ICO guidelines (hosted by IAPB) was ingested instead.

---

## C. Document Processing

Implemented in `backend/app/services/rag_ingestion.py` (`ClinicalDocumentProcessor`):
- Supports `.pdf` (via `pymupdf` page-by-page extraction retaining `1-indexed` `page_number`), `.txt`, and `.md` (preserving `page_number=None`).
- Strips recurring PDF headers/footers and rejoins line-break hyphenated words.
- Preserves Markdown `#`..`####` section headings and numbered/title-case PDF headings (`_NUMBERED_HEADING_RE`, `_is_likely_pdf_heading`).
- Performs sentence-aware chunking (`target_chars=850`, `max_chars=1200`, `min_chunk_chars=90`, `overlap_sentences=1`) retaining full citation metadata (`chunk_id`, `document_id`, `document_title`, `organization`, `publication_year`, `page_number`, `section`, `source_url`, `content`, `content_hash`).
- Deduplicates identical files by raw SHA-256 and identical normalized chunks by `content_hash`.
- On the 4 verified real sources, ingestion produced **4 documents, 880 unique clinical chunks**, skipping **3 duplicate chunks**, in `1.6s`.

---

## D. Retrieval Architecture

Implemented in `backend/app/services/rag_retrieval.py` (`BGEEmbeddingProvider`, `HybridClinicalRetriever`):
- **Semantic Embeddings:** `sentence-transformers` with **`BAAI/bge-small-en-v1.5`** (384-D L2-normalized vectors, BGE query prefix `"Represent this sentence for searching relevant passages: "`).
- **Vector Index:** **`faiss.IndexFlatIP`** (exact inner-product / cosine similarity), with NumPy fallback when FAISS is unavailable.
- **Lexical Retrieval:** `rank_bm25.BM25Okapi` paired with `tokenize_clinical_text()`, preserving clinical identifiers (`4-2-1`, `anti-vegf`, `npdr`, `pdr`, `dme`, `hba1c`, `icdr`, `irma`).
- **Hybrid Fusion:** Reciprocal Rank Fusion ($\text{RRF}$, $k=60$) combining top semantic and BM25 candidate pools with `content_hash` deduplication.
- **Disk Index Cache:** Persists chunks and precomputed BGE embeddings in `backend/data/clinical_index/` keyed by corpus + model fingerprint; detects source modifications automatically for re-indexing.

---

## E. Evidence-Based Answering

Implemented in `backend/app/services/clinical_rag_service.py` (`ClinicalRAGService`):
- **Evidence Sufficiency & Safe Abstention:** `_assess_evidence()` evaluates top-3 semantic cosine scores and meaningful clinical term overlap. Out-of-domain or unsupported queries (e.g., `"How do you repair a broken refrigerator compressor?"`, `"What chemotherapy regimen treats pancreatic adenocarcinoma?"`) trigger `answer_status="insufficient_evidence"`, `evidence_sufficient=False`, empty `citations`, and explicit `abstention_reason`.
- **Cross-Source Divergence:** `_detect_source_divergence()` detects multi-source interval or conditional protocol differences (e.g., annual vs. biennial screening intervals across guidelines) and appends a structured nuance warning citing the sources.
- **Retrieval-Only & Optional LLM Modes:** By default (`llm_provider=None`), generates a strictly extractive grounded summary directly from top verified passages (`answer_status="retrieval_only"`). When `GEMINI_API_KEY` is configured (`GeminiLLMProvider`, key sent via `x-goog-api-key` header and excluded from settings serialization/logs), any LLM draft is verified against retrieved `[chunk_id]` tags before acceptance, falling back to `retrieval_only` if the LLM times out, is unavailable, or fabricates unverified citations.

---

## F. Citation Verification

Implemented in `backend/app/services/citation_verifier.py` (`CitationVerifier`, `VerifiedCitation`):
- Rejects unknown `document_id` and invalid/missing `chunk_id`.
- Preserves `page_number=None` verbatim for non-paginated `.txt` sources (never invents page numbers).
- Confirms every `supporting_excerpt` matches normalized text inside its registered `ClinicalChunk.content`.
- `verify_answer_citations()` parses inline `[chunk_id]` tags from candidate LLM answers and rejects any response containing invalid or unsupported references.

---

## G. API

- **Endpoint:** `POST /api/v1/clinical-rag/query` (`backend/app/api/v1/clinical_rag.py`, `backend/app/schemas/clinical_rag.py`, wired in `backend/app/main.py`).
- **Request:** `ClinicalRagQueryRequest` (`question`, `top_k` `1..15`, `include_sources`).
- **Response:** `ClinicalRagQueryResponse` (`query_id`, `question`, `answer`, `answer_status`, `evidence_sufficient`, `abstention_reason`, `retrieved_chunks`, `citations`, `retrieval_metadata`, `limitations`, `processing_duration_ms`).
- **Error Handling:** `422` for blank/invalid `question` or out-of-range `top_k`; `503` (`clinical_rag_unavailable`) if corpus index is unavailable; sanitized `500` on unexpected errors.

---

## H. Testing

| Command | Result | Coverage |
|---|---|---|
| `python -m compileall backend src` | Passed (`exit 0`) | Bytecode/syntax check across `backend/` and `src/` |
| `python -m pytest backend/tests -v` | Passed (`38 passed, 0 failed, 0 skipped`) | Ingestion (3), Retrieval/RRF (4), Citation/Service/API incl. real corpus integration (6), plus existing Grad-CAM (6), Health (3), Image Validation (4), Model Service (5), Predict API (7) |
| `python -m unittest discover -s tests -v` | Passed (`11 tests OK`) | Preserved legacy `tests/test_framework.py` suite |
| OpenAPI Path Check | Passed (`exit 0`) | Verified registered paths: `['/api/v1/health', '/api/v1/predict', '/api/v1/clinical-rag/query', '/']` |

*(Note: After `pytest backend/tests` passed 38/38, only documentation files `backend/docs/clinical-rag-architecture.md` and `backend/docs/PROMPT_07_IMPLEMENTATION_REPORT.md` were written.)*

---

## I. Retrieval Evaluation

Executed `python backend/tests/evaluate_clinical_rag.py` directly against the real 4-document, 880-chunk BGE + FAISS + BM25 index (`EVAL_DATASET`: 8 answerable clinical questions + 2 out-of-domain abstention cases):

- **Answerable Recall@5 (Hit@5):** `8/8` (`100.0%`)
- **Mean Precision@5:** `0.850`
- **Mean Reciprocal Rank (MRR@5):** `0.917`
- **Sufficiency Acceptance:** `8/8` (`100.0%`)
- **Abstention Accuracy:** `2/2` (`100.0%`)
- **Verified Citations:** `40/40` (`100.0%`)

---

## J. Preservation Check

`git status -s` verified zero modifications to:
- `frontend/` (Next.js app untouched)
- `src/` (`hybrid_model.py`, `preprocess.py`, `train.py` untouched)
- `models/*.pth` (all checkpoints untouched)
- `app/rag_engine.py`, `app/knowledge_graph.py`, `app.py`, `app_gradio.py`, `tests/test_framework.py` untouched
- `/api/v1/health` and `/api/v1/predict` routes preserved and passing regression tests

---

## K. Known Limitations

1. Live Gemini synthesis (`GEMINI_API_KEY`) was verified via unit test doubles (`_MockLLMProvider`) rather than an external live Gemini API key call; retrieval-only grounded mode (`BAAI/bge-small-en-v1.5` + `BM25Okapi` + RRF) runs 100% locally without external LLM API keys.
2. Direct downloadable PDFs for AAO Preferred Practice Pattern® (login-gated) and global 2017 ICO PDF (`404`) could not be fetched without authentication, so retrieved ICO coverage comes from the official VISION 2020 India ICO adaptation (`2015`) alongside WHO (`2020`), IDF (`2017`), and peer-reviewed CC-BY review `PMC13796966` (`2026`).
3. Initial cold CPU embedding generation for 880 chunks takes ~4 minutes once when building `backend/data/clinical_index/`; subsequent startups/queries load the cached embeddings in milliseconds (~40–90 ms per query).

---

## L. Next Recommended Phase

**Visual RAG Upgrade (Real 256-D APTOS Reference Case Indexing & Retrieval)** or **Frontend Integration Phase** connecting the Next.js `/analyze`, `/analysis/[id]`, and `/knowledge-base` interfaces to `GET /api/v1/health`, `POST /api/v1/predict`, and `POST /api/v1/clinical-rag/query`.
