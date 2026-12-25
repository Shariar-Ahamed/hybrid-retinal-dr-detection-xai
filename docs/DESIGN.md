# Design Specification — PredictRX Retina Clinical Platform

## 1. Visual Identity & Clinical Light Theme (`frontend/src/app/globals.css`)

The production Next.js 16 platform (`https://xai.shariarahamed.com/`) uses a clean, high-contrast **Clinical Light Workstation** palette engineered for daylight ophthalmology desks, WCAG `axe-core` accessibility, and printable clinical clarity. *(The standalone Streamlit demo `app/app.py` preserves its dark graphite theme via `app/style.css`.)*

### ICDR Severity Semantic Palette (`frontend/src/constants/icdr.ts`)

| ICDR Grade | Severity Label | Triage Urgency |
| :---: | :--- | :--- |
| **Grade 0** | No DR | `Low Priority` (12–24 Months Routine Screening) |
| **Grade 1** | Mild NPDR | `Low-Moderate` (6–12 Months Follow-Up) |
| **Grade 2** | Moderate NPDR | `Moderate-High Priority` (**Referable DR**, 3–6 Months) |
| **Grade 3** | Severe NPDR | `Urgent` (**Vision-Threatening DR**, 2–4 Weeks) |
| **Grade 4** | Proliferative DR | `Immediate VTDR` (< 1 Week Vitreoretinal Care) |

---

## 2. Production Application Navigation (`frontend/src/app/`)

1. **Public Landing & Auth Routes:**
   - `/` — Clinical value proposition, interactive ICDR stage tabs, explainability showcase, and workflow overview.
   - `/login` & `/register` — Real FastAPI cookie/CSRF authentication (`Patient` self-registration, RBAC staff sign-in).
2. **Authenticated Dashboard Shell (`DashboardShell` + `Sidebar` + `Topbar`):**
   - **Dashboard (`/dashboard`):** Live backend readiness card (`Connected & Ready` badge, active variant, checkpoints), session KPIs, and ICDR distribution chart.
   - **Analyze Image (`/analyze`):**
     - `1. Retinal Fundus Upload` (drag/drop up to `20 MB`, preview & replace controls, sample inspection).
     - `3. Patient Context & Screening Options` (consent status pills, `Eye Laterality` `OD`/`OS`/`OU`, CNN-CBAM variant selector, `Top-K`, `Visual RAG Grade Filter`, optional Clinical RAG prompt).
   - **Analysis Result (`/analysis/[id]`):** Scan metadata & OOD status, 5-stage probability bars, HITL clinical safeguards card, interactive **Grad-CAM++** viewer (`Side-by-Side`, `Overlay`, `Heatmap`, `Original`), **408-Case Visual RAG** cards, and citation-grounded **Clinical RAG** panel.
   - **Patients (`/patients`, `/patients/me`, `/patients/me/medical-history`, `/patients/me/consents`):** 1:1 Patient profile (`PT-*`), patient-reported vs clinician-verified medical history, and versioned consents; clinic directory for staff roles.
   - **History (`/history`) & Reports (`/reports`):** Paginated PostgreSQL screening history and **ReportLab PDF** clinical certificate downloads.
   - **Knowledge Base (`/knowledge-base`) & Settings (`/settings`):** Curated clinical guideline explorer and workspace configuration.
