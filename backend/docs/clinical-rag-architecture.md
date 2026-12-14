# PredictRX Retina — Clinical RAG Architecture & Evidence Pipeline

## 1. Overview

The upgraded **Clinical RAG** subsystem replaces the legacy prototype (`app/rag_engine.py`, which used TF-IDF over 12 hardcoded summary entries) with a modular, traceable, evidence-grounded retrieval and question-answering pipeline inside `backend/app/`:

- `backend/app/services/rag_ingestion.py` (`ClinicalDocumentProcessor`)
- `backend/app/services/rag_retrieval.py` (`BGEEmbeddingProvider`, `HybridClinicalRetriever`)
- `backend/app/services/citation_verifier.py` (`CitationVerifier`, `VerifiedCitation`)
- `backend/app/services/clinical_rag_service.py` (`ClinicalRAGService`, `GeminiLLMProvider`)
- `backend/app/schemas/clinical_rag.py`
- `backend/app/api/v1/clinical_rag.py` (`POST /api/v1/clinical-rag/query`)

---

## 2. Authoritative Knowledge Sources

Sources are stored in `backend/data/clinical_guidelines/` and tracked with cryptographic SHA-256 hashes and provenance metadata in `backend/data/clinical_guidelines/sources_manifest.json`:

| Document ID | Title | Organization | Year | License / Access | File |
|---|---|---|---|---|---|
| `who-dr-screening-2020` | *Diabetic retinopathy screening: a short guide. Increase effectiveness, maximize benefits and minimize harm* | World Health Organization (WHO Regional Office for Europe) | 2020 | CC BY-NC-SA 3.0 IGO (ISBN 9789289055321) | `who_dr_screening_short_guide_2020.pdf` (104 pages) |
| `ico-vision2020-dr-2015` | *Guidelines for Diabetic Eye Care in India (Adapted from ICO Guidelines for Diabetic Eye Care)* | VISION 2020: The Right to Sight - INDIA (Adapted from International Council of Ophthalmology) | 2015 | For non-commercial use | `ico_guidelines_diabetic_eye_care_india_2015.pdf` (40 pages) |
| `idf-t2d-primary-care-2017` | *IDF Clinical Practice Recommendations for managing Type 2 Diabetes in Primary Care* | International Diabetes Federation (IDF) | 2017 | Copyright IDF 2017 (ISBN 978-2-930229-85-0) | `idf_t2d_clinical_practice_recommendations_2017.pdf` (43 pages) |
| `pmc13796966-dr-review-2026` | *Diabetic retinopathy: epidemiology, risk factors, mechanisms, clinical features, diagnosis and management* | *Signal Transduction and Targeted Therapy* (`PMC13796966`, DOI: `10.1038/s41392-026-03087-4`) | 2026 | CC BY 4.0 Open Access | `pmc13796966_dr_clinical_review_2026.txt` (structured JATS sections) |

### Source Access Limitations
- Direct **AAO Preferred Practice Pattern® (PPP)** PDF download on `aao.org` requires member login (`secure.aao.org/aao/Login`) and was therefore **not** scraped or fabricated.
- Standalone global **ICO Guidelines for Diabetic Eye Care (2017)** PDF URL on `icoph.org` returned HTTP 404; the official VISION 2020 India adaptation of the ICO guidelines (`2015`, 40-page PDF from IAPB) plus the open-access WHO (`2020`) and *Signal Transduction and Targeted Therapy* (`PMC13796966`, `2026`) clinical review provide verified ICDR/4-2-1/DME/triage coverage without inventing missing guidelines.

---

## 3. Document Ingestion & Chunking Strategy

`ClinicalDocumentProcessor` handles `.pdf`, `.txt`, and `.md` documents:

1. **Extraction & Boilerplate Cleaning**:
   - PDFs are parsed page-by-page using `pymupdf` (`1-indexed` `page_number` preserved).
   - Recurring running headers/footers (e.g., `"For non-commercial use"`, `"VISION 2020: The Right to Sight..."`, standalone page digits) and PDF end-of-line word hyphenation are stripped cleanly.
   - Section headings are tracked from Markdown `# / ## / ###` headers (`.txt`/`.md`) and numbered/title-case headings in PDFs.
2. **Sentence-Aware Clinical Chunking**:
   - Spans are split at sentence boundaries (`target_chars=850`, `max_chars=1200`, `min_chunk_chars=90`, `overlap_sentences=1`) so multi-clause criteria (e.g., ETDRS 4-2-1 thresholds) are not cut mid-sentence.
   - Chunks retain complete provenance: `chunk_id`, `document_id`, `document_title`, `organization`, `publication_year`, `page_number`, `section`, `source_url`, `document_type`, `retrieval_date`, `license_or_access`, `content`, and normalized `content_hash` (`sha256`).
   - Unknown metadata fields on unmanifested files remain `None` rather than being invented.
3. **Deduplication & Re-Indexing**:
   - Duplicate files are skipped by raw SHA-256 and `document_id`.
   - Duplicate chunks are skipped by normalized lowercase whitespace-collapsed `content_hash`.
   - Corpus + chunking parameters produce `corpus_fingerprint`; `HybridClinicalRetriever` loads disk cache from `backend/data/clinical_index/` when fingerprints match and automatically rebuilds whenever source files change.

---

## 4. Hybrid Retrieval & Ranking Mechanism

`HybridClinicalRetriever` combines dense semantic vectors with sparse lexical scoring:

1. **Semantic Retrieval (`BGEEmbeddingProvider`)**:
   - Uses `sentence-transformers` with **`BAAI/bge-small-en-v1.5`** (384-dimensional L2-normalized embeddings).
   - Queries apply the BGE asymmetric retrieval instruction prefix (`"Represent this sentence for searching relevant passages: "`).
   - Vector search executes on **`faiss.IndexFlatIP`** (exact inner-product / cosine similarity), with exact NumPy fallback if FAISS is absent.
2. **Lexical BM25 Retrieval (`BM25Okapi`)**:
   - Powered by `rank_bm25.BM25Okapi` over `document_title + section + content`.
   - `tokenize_clinical_text()` preserves compound ophthalmic/clinical identifiers (`4-2-1`, `anti-vegf`, `npdr`, `pdr`, `dme`, `hba1c`, `icdr`, `irma`, `nvd`, `nve`) alongside split sub-tokens.
3. **Reciprocal Rank Fusion (RRF)**:
   $$\text{RRF}(d) = \frac{w_{\text{dense}}}{k + r_{\text{dense}}(d)} + \frac{w_{\text{bm25}}}{k + r_{\text{bm25}}(d)}, \quad k = 60$$
   - Fuses top candidate pools (`max(4 * top_k, 25)`), deduplicates by `content_hash`, and preserves individual `semantic_score`, `bm25_score`, `semantic_rank`, `bm25_rank`, and `rrf_score`.

---

## 5. Evidence Validation, Citation Verification & Abstention

### Evidence Sufficiency & Abstention (`_assess_evidence`)
Before generating any clinical answer:
- Checks `max_sem` (best semantic cosine score in top-3) and `lexical_overlap` (fraction of non-stopword query terms present in top-3 passages + titles + sections).
- Explicitly abstains (`answer_status = "insufficient_evidence"`, `evidence_sufficient = False`, empty `citations`) when:
  - Both semantic support and lexical grounding fail (`max_sem < 0.58` and `lexical_overlap < 0.50` / zero BM25), OR
  - Query clinical terminology is poorly aligned (`lexical_overlap < 0.35` and `max_sem < 0.78`), preventing out-of-domain queries (e.g., unrelated oncology regimens or appliance repair) from producing extrapolated medical answers.

### Cross-Source Divergence Surfacing
- `_detect_source_divergence()` checks top passages across distinct source documents for differing protocols (e.g., annual 12-month vs. biennial 24-month screening intervals, or conditional vs. contraindicated statements) and appends a structured nuance note citing all relevant sources.

### Citation Verification (`CitationVerifier`)
Every returned `VerifiedCitation` is validated:
1. `chunk_id` exists in active corpus index.
2. `document_id` matches chunk's registered parent document.
3. `page_number` matches verbatim (`None` stays `None` for non-paginated `.txt` sources).
4. `supporting_excerpt` matches normalized text inside `chunk.content`.
5. For optional LLM synthesis (`GeminiLLMProvider` via `GEMINI_API_KEY` env var / `x-goog-api-key` header, never logged): `verify_answer_citations()` validates every `[chunk_id]` tag against retrieved `allowed_chunk_ids`. Any draft with missing or invalid/fabricated citations is rejected and replaced cleanly with verified extractive synthesis (`answer_status = "retrieval_only"`).

---

## 6. Clinical RAG API Contract

### Endpoint
`POST /api/v1/clinical-rag/query` (`application/json`)

### Request Schema (`ClinicalRagQueryRequest`)
```json
{
  "question": "What is the 4-2-1 rule for severe non-proliferative diabetic retinopathy?",
  "top_k": 5,
  "include_sources": true
}
```

### Successful Response (`200 OK`, Retrieval-Only Grounded)
```json
{
  "query_id": "crag_8f21a90c4b11",
  "question": "What is the 4-2-1 rule for severe non-proliferative diabetic retinopathy?",
  "answer": "Based strictly on the retrieved clinical guideline passages (retrieval-only grounded mode): ...",
  "answer_status": "retrieval_only",
  "evidence_sufficient": true,
  "abstention_reason": null,
  "retrieved_chunks": [
    {
      "chunk_id": "pmc13796966-dr-review-2026__txt_0015",
      "document_id": "pmc13796966-dr-review-2026",
      "document_title": "Diabetic retinopathy: epidemiology, risk factors, mechanisms, clinical features, diagnosis and management",
      "page_number": null,
      "section": "Non-proliferative diabetic retinopathy",
      "content": "...",
      "rank": 1,
      "rrf_score": 0.03252,
      "semantic_score": 0.8005,
      "bm25_score": 27.95,
      "semantic_rank": 1,
      "bm25_rank": 1
    }
  ],
  "citations": [
    {
      "citation_id": "pmc13796966-dr-review-2026__txt_0015",
      "chunk_id": "pmc13796966-dr-review-2026__txt_0015",
      "document_id": "pmc13796966-dr-review-2026",
      "document_title": "Diabetic retinopathy: epidemiology, risk factors, mechanisms, clinical features, diagnosis and management",
      "organization": "Signal Transduction and Targeted Therapy (PMC13796966 / DOI: 10.1038/s41392-026-03087-4)",
      "publication_year": 2026,
      "page_number": null,
      "section": "Non-proliferative diabetic retinopathy",
      "source_url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC13796966/",
      "supporting_excerpt": "..."
    }
  ],
  "retrieval_metadata": {
    "embedding_model": "BAAI/bge-small-en-v1.5",
    "vector_backend": "FAISS IndexFlatIP",
    "generation_mode": "extractive_retrieval_only",
    "total_indexed_chunks": 880,
    "total_indexed_documents": 4,
    "conflict_detected": false
  },
  "limitations": [
    "No external LLM configured; returned verified extractive evidence directly from indexed guidelines."
  ],
  "processing_duration_ms": 58.4
}
```

### Insufficient Evidence Response (`200 OK`)
Returns `"answer_status": "insufficient_evidence"`, `"evidence_sufficient": false`, explanatory `abstention_reason`, and `"citations": []`.

### Error Responses
- `422 Unprocessable Content`: blank/short `question` or `top_k` outside `1..15`.
- `503 Service Unavailable`: `detail.code = "clinical_rag_unavailable"` when the clinical index cannot be initialized or is empty.
- `500 Internal Server Error`: sanitized `detail.code = "clinical_rag_error"`.
