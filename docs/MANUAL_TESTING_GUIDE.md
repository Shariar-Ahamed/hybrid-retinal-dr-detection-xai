# Manual Testing Guide — RetinaRAG Clinical Workstation

Use this checklist to verify the live **Streamlit Cloud** deployment (`https://hybrid-retinal-dr-detection-xai.streamlit.app/`) as well as local builds before competition evaluation.

---

## 1. Automated Verification (Run First)

```bash
python -m unittest discover -s tests -v
```
Confirm all **11 unit tests** pass (`OK`), covering:
- `ChannelAttention` & `SpatialAttention` tensor dimensions
- `efficientnet_b0`, `densenet121`, `resnet50` forward passes + L2-normalized `256-D` embeddings
- Border cropping & Ben Graham preprocessing (`224x224`)
- `RetinalVisualVectorDB` retrieval + `ClinicalGuidelineRAGEngine` synthesis & Q&A
- `compute_systemic_risk_profile`, `evaluate_clinical_safeguards`, `render_knowledge_graph_svg`
- `render_rag_visual_evidence_card` + ReportLab `%PDF-` compilation

---

## 2. Pre-Inference OOD & Quality Gate Tests (Tab 1)

| Test Case | Input Action | Expected Behavior |
| :--- | :--- | :--- |
| **Non-Retinal Image** | Upload a photo of a face, landscape, or screenshot | Rejected cleanly by `validate_retinal_fundus`; color spectrum or contrast warning displayed; **Panel 02/03 remain locked** in Streamlit. |
| **Monochrome / Grayscale** | Upload a grayscale image (`R == G == B`) | Rejected with `"Grayscale / monochrome image detected"` (`channel_diff < 8.0`). |
| **Severely Blurred Scan** | Upload a heavy Gaussian-blurred image | Rejected with `"Image appears severely blurred or out of focus"` (`Laplacian var < 4.0`). |
| **Valid Fundus Scan** | Upload a crisp color retinal fundus scan | Green `"OOD Quality Check Passed"` banner displays `Focus Var` and `R/B Ratio`; **Panel 02 & 03 unlock**. |

---

## 3. Core Screening, Dual RAG & Safeguard Tests (Tab 1)

1. **Image Display Controls:** Expand `"Image Preprocessing & Display Controls"`, adjust Brightness/Contrast/Sharpness sliders, verify live preview updates, and click **Reset Display Sliders**.
2. **Backbone Switching & RAM Stability:**
   - Run screening with `EfficientNet-B0 (Hybrid CBAM)` → verify `Checkpoint ready: best_dr_model_efficientnet_b0.pth` caption appears.
   - Switch to `DenseNet121 (Hybrid CBAM)` and `ResNet50 (Hybrid CBAM)` → confirm predictions execute cleanly without Streamlit Cloud RAM crash (`max_entries=1` cache eviction).
3. **Dual Vector DB Evidence:**
   - Inspect Top-3 Matched Verified Reference Cases (`APTOS-REF-*`) and cosine similarity bars.
   - Inspect Clinical Guideline Evidence Chunks & citations (`[ICDR-G*]`, `[PREDICTRX-MED-*]`).
4. **Systemic Risk & HITL Safeguards:**
   - Enter `HbA1c = 9.5`, `Duration = 16`, `Systolic BP = 165` → confirm risk modifiers trigger (`Elevated` / `Critical Complication Risk`) and **Knowledge Graph SVG** updates dynamically.
   - Verify HITL Escalation banner triggers whenever predicted `Grade >= 3` or confidence `< 70.0%`.
5. **Zero-PHI PDF Download:** Click **Download Verified Clinical PDF**, open the `.pdf`, and confirm crisp light-theme side-by-side Fundus + Vector DB chart, risk metrics, citations, and Ophthalmologist Sign-Off block.
6. **Session KPIs & History Table:** Verify KPI cards increment (`Session Scans Screened`, `Non-Referable`, `Referable DR`, `Urgent VTDR`) and a new row appears in `Local Session Screening Log`.

---

## 4. Vector DB Explorer & Benchmarks Verification (Tabs 2 & 3)

1. **Tab 2 (`Vector DB Explorer & Knowledge Graph`):**
   - Select `Grade 2: Moderate NPDR`, `HbA1c = 8.5`, ask *"What medication safeguards apply when lowering HbA1c rapidly or treating macular edema risk?"* → verify offline grounded RAG response + citations (`[PREDICTRX-MED-01]`, `[PREDICTRX-MED-02]`) + updated SVG graph.
   - *(Optional)* Enter a valid Gemini API key and verify `mode` switches to `Gemini LLM RAG` without error.
2. **Tab 3 (`Architecture & Benchmarks`):**
   - Confirm parameter table (`~4.0M`, `~7.0M`, `~23.5M`), checkpoint status (`Trained Weights Loaded`), and APTOS 2019 hold-out validation QWK (`0.8766`, `0.8727`, `0.8588`) render cleanly.
