# Engineering, Clinical Safety & Contribution Rules — RetinaRAG

All contributors and AI coding agents modifying this repository must adhere strictly to the following rules.

---

## 1. Clinical Safety & Responsible AI Rules
1. **Zero-PHI Enforcement:** Never persist patient names, case IDs, notes, or uploaded retinal images to disk, external analytics, or cloud databases. All inference and PDF generation (`app/report_generator.py`) must remain strictly in RAM.
2. **Pre-Inference OOD Gate Mandatory:** Never bypass `validate_retinal_fundus()` before calling `model.forward_with_embedding()`. Invalid, monochrome, or blurred scans must always be blocked cleanly.
3. **HITL Escalation Integrity:** Never suppress `evaluate_clinical_safeguards()` escalation warnings for `confidence < 70.0%`, Vision-Threatening DR (`grade >= 3`), or fallback ImageNet mode.
4. **Anti-Hallucination RAG Grounding:** All RAG prompts and deterministic explanations must cite explicit document IDs (`[ICDR-G*]`, `[PREDICTRX-MED-*]`, `[PREDICTRX-CV-01]`, `[PREDICTRX-RENAL-01]`) and never fabricate clinical guidelines or patient outcomes.
5. **No Heuristic Saliency Fallbacks:** Explainability must remain centered on Dual Vector DB Retrieval (`256-D` case similarity + clinical guideline chunks) and the PredictRx Knowledge Graph—do not reintroduce ungrounded Grad-CAM overlays.

---

## 2. Code Quality & Architecture Rules
1. **Backbone & Dimension Consistency:** Any new backbone added to `HybridDRPredictor` must preserve sequential CBAM attention (`channel_attention` + `spatial_attention`), `num_classes=5`, and an L2-normalized `256-D` embedding output.
2. **Streamlit Cloud Memory Safety:** Keep `load_trained_model` bounded (`max_entries=1`) so switching backbones does not exhaust Streamlit Community Cloud free-tier RAM.
3. **Dependency Sync:** Keep `requirements.txt` and `packages.txt` strictly aligned with imports used by `app/app.py`, `src/`, and `tests/`.
4. **Graceful Degradation:** Maintain transparent fallbacks from `faiss` to `numpy` inner-product search and from live `Gemini 2.5 Flash` REST synthesis to the offline deterministic synthesizer.

---

## 3. Repository & Security Hygiene Rules
1. **No Raw Datasets or Secrets in Git:** Never commit Kaggle `data/aptos2019/` image archives, `.env` files, `GEMINI_API_KEY`, or GitHub/GitLab Personal Access Tokens inside `.git/config` or source files.
2. **Track Checkpoints via Git LFS:** All `.pth` model weights must stay tracked under Git LFS (`.gitattributes`: `*.pth filter=lfs ...`).
3. **Verification Before Commit/Push:** Always run `python -m unittest discover -s tests -v` and `python -m py_compile` on modified Python files before pushing to `main`.
