# Design Specification — RetinaRAG Clinical Workstation UI/UX

## 1. Visual Identity & Color System

The clinical interface (`app/style.css` & `app.py`) follows a **Dark Graphite / Brushed Slate Clinical Workstation** aesthetic designed for glare-free retinal image inspection in low-light ophthalmology environments.

| Design Token | Hex / Value | Usage |
| :--- | :--- | :--- |
| **Primary App Background** | `#141517` | Main viewport background for minimal eye strain during fundus review. |
| **Card / Panel Surface** | `#181a1e` / `#1c1e22` | Elevated containers, expanders, and metric cards. |
| **Subtle Border / Divider** | `#23262d` / `#2d3037` | 1px hairline container framing without heavy shadows. |
| **Primary Typography** | `DM Sans` (Google Fonts fallback to system sans-serif) | Clean clinical readability; icon fonts (`Material Symbols`) explicitly protected in `app/style.css`. |
| **Clinical Text Hierarchy** | `#f9fafb` (Headings), `#eceef2` (Body), `#9ca3af` (Muted labels) | High-contrast text legibility on dark surfaces. |
| **Accent Blue (Active / RAG)** | `#4f75ff` / `#38bdf8` / `#60a5fa` | Primary interactive highlights, guideline chunk bars, and RAG badges. |

### ICDR Severity Semantic Palette (`app/knowledge_graph.py` & `app/report_generator.py`)

| ICDR Grade | Severity Label | Accent Hex | PDF Badge Bg | PDF Text |
| :---: | :--- | :---: | :---: | :---: |
| **Grade 0** | No DR | `#22c55e` (Green) | `#dcfce7` | `#15803d` |
| **Grade 1** | Mild NPDR | `#38bdf8` (Sky Blue) | `#e0f2fe` | `#0369a1` |
| **Grade 2** | Moderate NPDR | `#eab308` (Amber) | `#fef9c3` | `#854d0e` |
| **Grade 3** | Severe NPDR | `#f97316` (Orange) | `#ffedd5` | `#9a3412` |
| **Grade 4** | Proliferative DR | `#ef4444` (Red) | `#fee2e2` | `#b91c1c` |

---

## 2. Layout Architecture

### Top Header & Live KPI Strip
1. **Workstation Header:** Displays title (`Diabetic Retinopathy Screening, Severity & RAG Triage`), architecture subtitle, and status pills (`FAISS / Cosine Vector Store`, `APTOS 2019 • 5-Stage ICDR`, `Zero-PHI Session`).
2. **4-Card KPI Telemetry Bar:**
   - `Session Scans Screened` (Local In-Memory)
   - `Non-Referable (Grade 0–1)` (Routine Follow-Up)
   - `Referable DR (Grade ≥ 2)` (Ophthalmology Referral)
   - `Urgent VTDR (Grade ≥ 3)` (Priority Escalation)

### Three-Tab Navigation
1. **Tab 1 — Clinical Screening & RAG Triage:**
   - **Left Column (`1.05` ratio):**
     - `01` Retinal Fundus Image Input (File Upload / Camera Capture + Preprocessing & Display sliders: Brightness, Contrast, Sharpness + Ben Graham toggle).
     - `02` Patient & Systemic Risk Profile (Optional metadata: Name, ID, Age, Sex, Laterality, HbA1c %, Duration, Systolic BP, Clinical Notes).
     - `03` Model & RAG Execution (Backbone selector, RAG Retrieval Mode selector, Top-K slider, optional Gemini API key, Run & Reset actions).
   - **Right Column (`1.95` ratio):**
     - Idle Workstation Specification Grid (4 cards) prior to first scan.
     - Active Report: Side-by-side Validated Scan & High-DPI RAG Visual Evidence Card, Grounded RAG Summary, 5-Class Posterior Bars, Top-3 Visual Reference Cases, Retrieved Guideline Chunks, Safeguards Alert Box, SVG Knowledge Graph, and Zero-PHI PDF Download.
     - Full-width In-Memory Session Screening Log table below.
2. **Tab 2 — Vector DB Explorer & Knowledge Graph:** Standalone query console with simulated Grade, HbA1c, Duration, BP inputs and live Knowledge Graph preview.
3. **Tab 3 — Architecture & Benchmarks:** Model comparison specs (parameter counts, CBAM specs, checkpoint loading verification, and APTOS 2019 hold-out benchmark table).

---

## 3. Print-Ready PDF Design (`app/report_generator.py`)
Unlike the dark workstation UI, the compiled ReportLab PDF switches automatically to a crisp **white clinical theme** (`light_theme=True` on `render_rag_visual_evidence_card`), US Letter page size, structured patient/systemic tables, color-coded ICDR triage badges, safeguard warnings, and a formal ophthalmologist sign-off footer.
