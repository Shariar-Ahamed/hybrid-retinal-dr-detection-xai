# Engineering, Clinical Safety & Contribution Rules — PredictRX Retina

All contributors and AI coding agents modifying this repository must adhere strictly to the following rules.

---

## 1. Clinical Safety & Responsible AI Rules
1. **Consent & RBAC Enforcement:** Persistent patient scans and medical histories require active patient consents (`ai_screening`, `clinical_storage`) and server-verified RBAC clinic/ownership checks (`backend/app/services/rbac.py`).
2. **Pre-Inference OOD Gate Mandatory:** Never bypass `image_validation_service` (or `validate_retinal_fundus` in `app/`) before running neural inference. Monochrome, blurred, dark, or non-retinal uploads must always be rejected cleanly.
3. **HITL Escalation Integrity:** Never suppress human-in-the-loop escalation warnings when `confidence < 70.0%` or `grade >= 3` (Vision-Threatening DR).
4. **Anti-Hallucination RAG Grounding:** Clinical explanations and Q&A answers must remain grounded in indexed guideline documents (WHO, ICO, IDF, PMC) with explicit citations and automatic deterministic retrieval fallback when Gemini synthesis is unavailable.
5. **Real Layer Grad-CAM++ & Verified Case Matching:** Explainability overlays must originate from real model activations (`cbam_refined_features`) alongside indexed reference cases (`backend/data/visual_index/`).

---

## 2. Code Quality, Auth & Security Rules
1. **Credential & Secret Hygiene:** Never commit `.env`, database URIs with live credentials, `AUTH_JWT_SECRET`, `GEMINI_API_KEY`, or private storage blobs (`backend/storage/`, `temp/masuma-env-file/`).
2. **Browser Auth & CSRF Reliability:** Keep `/api/v1/*` routed cleanly (including Next.js same-origin rewrites in `frontend/next.config.ts`) and preserve automatic single-flight token refresh + CSRF header synchronization in `frontend/src/lib/api/client.ts`.
3. **ZeroGPU Compatibility (`hf_api_entry.py`):** Always import `spaces` before `torch` and prewarm app state prior to `demo.launch()` so Hugging Face Free Spaces stay within Gradio's startup limits.
4. **Verification Before Pushing to `main`:**
   - `python -m pytest backend/tests/test_health.py backend/tests/test_deployment_preflight.py backend/tests/test_production_readiness.py -q`
   - `python -m unittest discover -s tests -v`
   - `cd frontend && npx tsc --noEmit && npm run lint && npm test && npm run build`
