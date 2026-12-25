# PredictRX Retina — Next.js Frontend (Phase 1 UI Foundation)

Responsive, frontend-first medical AI SaaS interface for **PredictRX Retina** built with **Next.js (App Router)**, **TypeScript**, **Tailwind CSS**, and **Lucide React**.

> **Phase 1 Scope:** Frontend-only implementation using local state and clearly labeled demonstration data. No backend FastAPI calls, real model inference, Grad-CAM computation, or database persistence are active yet.

## Implemented Routes

- `/` — Product & clinical overview landing page
- `/login` — Clinician sign-in UI (validation, visibility toggle, forgot-password preview)
- `/register` — Account registration UI (validation, confirm password, visibility toggles)
- `/dashboard` — Screening overview metrics, 5-stage distribution chart, recent analyses & patient activity
- `/analyze` — Retinal fundus upload/sample selector, simulated quality/OOD states, patient form, demo analysis launch
- `/analysis/[id]` — Full demonstration results, 5-stage probabilities, Grad-CAM placeholder + opacity control, Clinical RAG Q&A, similar case cards, HITL notices, doctor review toggle, PDF preview modal
- `/patients` — Patient directory table with search, status filter, and details modal
- `/history` — Analysis history table with search, severity, patient, and date filters
- `/reports` — Report list and demonstration preview modal
- `/knowledge-base` — Searchable curated ICDR & PredictRx guidelines + local keyword Q&A demo
- `/settings` — Local workspace preferences and application status

## Local Development

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

## Verification Commands

```bash
npx tsc --noEmit
npm run lint
npm run build
```
