import React from "react";
import { Activity, AlertTriangle, CheckCircle2, Clock, Database, ShieldCheck } from "lucide-react";

export function HeaderKPIs({
  engineStatus,
  vectorBackend,
  dbBackend,
  dbPersistent,
  stats,
  onRetryHealth,
}) {
  const statusBadge =
    engineStatus === "online" ? (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-1 text-xs font-medium text-emerald-400">
        <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
        Engine Online • {vectorBackend}
      </span>
    ) : engineStatus === "waking" ? (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-xs font-medium text-amber-300">
        <Clock className="h-3.5 w-3.5 animate-spin" />
        Waking HF ML Engine...
      </span>
    ) : (
      <button
        type="button"
        onClick={onRetryHealth}
        className="inline-flex items-center gap-1.5 rounded-full border border-red-500/40 bg-red-500/10 px-2.5 py-1 text-xs font-medium text-red-400 hover:bg-red-500/20"
      >
        <AlertTriangle className="h-3.5 w-3.5" />
        Backend Unreachable • Retry
      </button>
    );

  return (
    <div className="space-y-3.5">
      <header className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#23262d] bg-[#181a1e] px-5 py-4">
        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-sky-400">
            HealthSphere AI • PredictRx Clinical Workstation
          </div>
          <h1 className="mt-0.5 text-xl font-bold tracking-tight text-slate-50 sm:text-2xl">
            Diabetic Retinopathy Screening, Severity &amp; RAG Triage
          </h1>
          <p className="mt-0.5 text-xs text-slate-400 sm:text-sm">
            Hybrid CNN-CBAM 5-Stage ICDR Grading • 256-D Vector Case Retrieval • Zero-PHI React + FastAPI Workstation
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {statusBadge}
          <span
            className={`inline-flex items-center gap-1 rounded-full border border-[#2d3037] bg-[#1c1e22] px-2.5 py-1 text-xs font-medium ${
              dbPersistent ? "text-sky-300" : "text-slate-300"
            }`}
          >
            <Database className="h-3.5 w-3.5 text-sky-400" />
            DB: {dbBackend}
          </span>
          <span className="inline-flex items-center gap-1 rounded-full border border-[#2d3037] bg-[#1c1e22] px-2.5 py-1 text-xs font-medium text-teal-400">
            <ShieldCheck className="h-3.5 w-3.5" />
            Zero-PHI Audit
          </span>
        </div>
      </header>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded-xl border border-[#23262d] bg-[#181a1e] px-4 py-3">
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            <span>Scans Screened</span>
            <Activity className="h-3.5 w-3.5 text-sky-400" />
          </div>
          <div className="mt-1 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-slate-50">{stats.scans}</span>
            <span className="text-xs font-medium text-sky-400">
              {dbPersistent ? "PostgreSQL Sync" : "Session Memory"}
            </span>
          </div>
        </div>

        <div className="rounded-xl border border-[#23262d] bg-[#181a1e] px-4 py-3">
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            <span>Non-Referable (0–1)</span>
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
          </div>
          <div className="mt-1 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-emerald-400">{stats.nodr}</span>
            <span className="text-xs font-medium text-emerald-400">Routine Follow-Up</span>
          </div>
        </div>

        <div className="rounded-xl border border-[#23262d] bg-[#181a1e] px-4 py-3">
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            <span>Referable DR (≥ 2)</span>
            <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
          </div>
          <div className="mt-1 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-amber-400">{stats.referable}</span>
            <span className="text-xs font-medium text-amber-400">Ophthalmology</span>
          </div>
        </div>

        <div className="rounded-xl border border-[#23262d] bg-[#181a1e] px-4 py-3">
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-slate-400">
            <span>Urgent VTDR (≥ 3)</span>
            <AlertTriangle className="h-3.5 w-3.5 text-red-400" />
          </div>
          <div className="mt-1 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-red-400">{stats.vtdr}</span>
            <span className="text-xs font-medium text-red-400">Priority Escalation</span>
          </div>
        </div>
      </div>
    </div>
  );
}
