import React, { useState } from "react";
import {
  AlertOctagon,
  BookOpen,
  ChevronDown,
  ChevronUp,
  Download,
  FileCheck2,
  Network,
  ShieldAlert,
} from "lucide-react";
import { FundusCompareSlider } from "./FundusCompareSlider.jsx";
import { RiskSimulator } from "./RiskSimulator.jsx";

export function ResultsDashboard({
  result,
  initialHba1c,
  initialYears,
  initialSbp,
  pdfLoading,
  onDownloadPdf,
}) {
  const [showGuidelines, setShowGuidelines] = useState(true);
  const [showKnowledgeGraph, setShowKnowledgeGraph] = useState(true);

  const { prediction, rag, safeguards, quality_metrics } = result;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#23262d] bg-[#181a1e] px-4 py-3">
        <div className="flex items-center gap-2">
          <span className="rounded bg-[#4f75ff]/20 px-2 py-0.5 text-[11px] font-bold text-[#60a5fa]">
            REPORT
          </span>
          <span className="text-sm font-semibold text-slate-100">
            Severity Assessment &amp; Vector DB Evidence
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-400">
            Focus Var: {quality_metrics.lap_var} • R/B: {quality_metrics.r_b_ratio}
          </span>
          <span className="rounded-full border border-[#2d3037] bg-[#1c1e22] px-2.5 py-0.5 text-[11px] font-medium text-sky-400">
            {rag.generator_mode}
          </span>
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <FundusCompareSlider
          originalB64={result.previews.original_b64}
          benGrahamB64={result.previews.ben_graham_b64}
        />

        <div className="flex flex-col justify-between rounded-xl border border-[#23262d] bg-[#181a1e] p-4">
          <div>
            <div className="mb-2.5 flex items-center justify-between border-b border-[#262930] pb-1.5">
              <span className="text-xs font-bold uppercase tracking-wide text-slate-100">
                Visual Vector DB: Nearest Cases
              </span>
              <span className="text-[11px] text-slate-400">256-D L2 Cosine</span>
            </div>
            <div className="space-y-2.5">
              {rag.similar_cases.map((c) => (
                <div key={c.case_id}>
                  <div className="mb-1 flex items-center justify-between text-xs">
                    <span className="flex items-center gap-1.5">
                      <code className="font-mono font-bold text-slate-100">{c.case_id}</code>
                      <span className="text-slate-400">• {c.grade_name}</span>
                      {c.grade_match && (
                        <span className="rounded border border-emerald-500/30 bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-400">
                          Match
                        </span>
                      )}
                    </span>
                    <span
                      className={`font-bold ${
                        c.grade_match ? "text-emerald-400" : "text-slate-400"
                      }`}
                    >
                      {c.similarity_pct.toFixed(1)}%
                    </span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#262930]">
                    <div
                      className="h-full rounded-full"
                      style={{
                        width: `${Math.min(100, c.similarity_pct)}%`,
                        backgroundColor: c.grade_match ? "#10b981" : "#94a3b8",
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="mt-4">
            <div className="mb-2.5 flex items-center justify-between border-b border-[#262930] pb-1.5">
              <span className="text-xs font-bold uppercase tracking-wide text-slate-100">
                Clinical Guideline Vector DB
              </span>
              <span className="text-[11px] text-slate-400">ICDR &amp; PredictRx</span>
            </div>
            {rag.retrieved_chunks.length === 0 ? (
              <p className="text-xs text-slate-400">
                Visual-only retrieval mode active. Switch to Dual Vector DB RAG for clinical guideline chunks.
              </p>
            ) : (
              <div className="space-y-2.5">
                {rag.retrieved_chunks.slice(0, 3).map((d) => {
                  const pct = Math.round(d.relevance_score * 100);
                  return (
                    <div key={d.doc_id}>
                      <div className="mb-1 flex items-center justify-between text-xs">
                        <span className="truncate pr-2">
                          <code className="rounded border border-sky-500/30 bg-sky-950/60 px-1.5 py-0.5 font-mono text-[11px] font-bold text-sky-400">
                            [{d.doc_id}]
                          </code>
                          <span className="ml-1.5 text-slate-200">{d.category}</span>
                        </span>
                        <span className="font-bold text-sky-400">{pct}%</span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#262930]">
                        <div
                          className="h-full rounded-full bg-blue-500"
                          style={{ width: `${Math.min(100, pct)}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>

      <div
        className="rounded-xl border border-[#23262d] bg-[#181a1e] p-5"
        style={{ borderLeftWidth: "4px", borderLeftColor: prediction.color }}
      >
        <div className="grid gap-5 lg:grid-cols-2">
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Predicted ICDR Severity
            </div>
            <div
              className="mt-1 text-2xl font-bold tracking-tight"
              style={{ color: prediction.color }}
            >
              Grade {prediction.grade_idx}: {prediction.grade_name}
            </div>
            <div className="mt-2 text-sm text-slate-200">
              Confidence:{" "}
              <code className="rounded bg-[#23262d] px-1.5 py-0.5 font-mono text-slate-50">
                {prediction.confidence_pct.toFixed(2)}%
              </code>{" "}
              • <strong>{prediction.triage_priority}</strong>
            </div>
            <div className="mt-1.5 text-xs font-medium text-sky-300">
              Recommended Window: {prediction.referral_window}
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              <span className="rounded-full border border-sky-500/40 bg-sky-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-sky-300">
                Mode: {result.rag_mode}
              </span>
              {rag.citations.map((cid) => (
                <span
                  key={cid}
                  className="rounded-full border border-[#2d3037] bg-[#1c1e22] px-2 py-0.5 font-mono text-[11px] text-slate-300"
                >
                  [{cid}]
                </span>
              ))}
            </div>
          </div>

          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Grounded RAG Clinical Synthesis
            </div>
            <div
              className="mt-2 text-xs leading-relaxed text-slate-300 sm:text-[13px]"
              dangerouslySetInnerHTML={{ __html: rag.explanation_html }}
            />
          </div>
        </div>

        <div className="mt-5 rounded-lg border border-[#262930] bg-[#141517] p-3.5">
          <div className="mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            5-Class ICDR Posterior Probability Distribution
          </div>
          <div className="space-y-2">
            {prediction.probabilities.map((item) => (
              <div key={item.grade}>
                <div className="mb-1 flex justify-between text-xs">
                  <span className="font-medium text-slate-300">
                    Grade {item.grade}: {item.name}
                  </span>
                  <span className="font-semibold" style={{ color: item.color }}>
                    {item.probability_pct.toFixed(2)}%
                  </span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-[#262930]">
                  <div
                    className="h-full rounded-full transition-all duration-300"
                    style={{
                      width: `${Math.max(1, item.probability_pct)}%`,
                      backgroundColor: item.color,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <RiskSimulator
        key={`${prediction.grade_idx}-${initialHba1c}-${initialYears}-${initialSbp}`}
        gradeIdx={prediction.grade_idx}
        initialHba1c={initialHba1c}
        initialYears={initialYears}
        initialSbp={initialSbp}
      />

      <div className="rounded-xl border border-[#23262d] bg-[#181a1e] p-4">
        <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
          <FileCheck2 className="h-4 w-4 text-emerald-400" />
          Visual Vector DB — Matched Reference Case Cards (256-D Embedding)
        </div>
        <div className="grid gap-3 md:grid-cols-3">
          {rag.similar_cases.map((sc) => (
            <div
              key={sc.case_id}
              className="rounded-lg border border-[#262930] bg-[#1c1e22] p-3"
              style={{
                borderTopWidth: "2px",
                borderTopColor: sc.grade_match ? "#10b981" : "#3b82f6",
              }}
            >
              <div className="flex items-center justify-between">
                <strong className="text-xs text-slate-100">
                  #{sc.rank} {sc.case_id}
                </strong>
                <span className="rounded-full border border-[#2d3037] bg-[#141517] px-2 py-0.5 text-[11px] font-semibold text-sky-300">
                  {sc.similarity_pct}%
                </span>
              </div>
              <div className="mt-1.5 text-xs font-semibold text-sky-300">
                Grade {sc.grade}: {sc.grade_name}
              </div>
              <p className="mt-1.5 text-[11px] leading-relaxed text-slate-300">
                <b>Lesions:</b> {sc.lesion_summary}
              </p>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
                <b>Outcome:</b> {sc.clinical_outcome}
              </p>
            </div>
          ))}
        </div>
      </div>

      {rag.retrieved_chunks.length > 0 && (
        <div className="rounded-xl border border-[#23262d] bg-[#181a1e]">
          <button
            type="button"
            onClick={() => setShowGuidelines((s) => !s)}
            className="flex w-full items-center justify-between px-4 py-3 text-left text-xs font-semibold text-slate-200 hover:bg-[#1c1e22]"
          >
            <span className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-sky-400" />
              Clinical Guideline Vector DB — Retrieved Evidence Chunks ({rag.retrieved_chunks.length})
            </span>
            {showGuidelines ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
          </button>
          {showGuidelines && (
            <div className="space-y-2.5 border-t border-[#23262d] p-4">
              {rag.retrieved_chunks.map((chunk) => (
                <div
                  key={chunk.doc_id}
                  className="rounded-lg border border-[#262930] border-l-4 border-l-blue-500 bg-[#1c1e22] p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <strong className="text-xs text-slate-100">
                      [{chunk.doc_id}] {chunk.title}
                    </strong>
                    <span className="rounded-full border border-[#2d3037] bg-[#141517] px-2 py-0.5 text-[11px] text-sky-300">
                      Score: {chunk.relevance_score.toFixed(3)}
                    </span>
                  </div>
                  <div className="mt-1 text-[11px] text-slate-400">
                    Source: {chunk.source} • {chunk.category}
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{chunk.content}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <div
        className="rounded-xl border border-[#23262d] bg-[#181a1e] p-4"
        style={{ borderLeftWidth: "4px", borderLeftColor: safeguards.status_color }}
      >
        <div className="flex items-center gap-2">
          {safeguards.escalation_required ? (
            <AlertOctagon className="h-4 w-4 text-orange-400" />
          ) : (
            <ShieldAlert className="h-4 w-4 text-emerald-400" />
          )}
          <span className="text-sm font-bold" style={{ color: safeguards.status_color }}>
            PredictRx Safeguards: {safeguards.status_label}
          </span>
        </div>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-slate-300">
          {safeguards.alerts.map((al, i) => (
            <li key={i}>{al}</li>
          ))}
        </ul>
      </div>

      <div className="rounded-xl border border-[#23262d] bg-[#181a1e]">
        <button
          type="button"
          onClick={() => setShowKnowledgeGraph((s) => !s)}
          className="flex w-full items-center justify-between px-4 py-3 text-left text-xs font-semibold text-slate-200 hover:bg-[#1c1e22]"
        >
          <span className="flex items-center gap-2">
            <Network className="h-4 w-4 text-sky-400" />
            PredictRx Retinal-Systemic Knowledge Graph
          </span>
          {showKnowledgeGraph ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </button>
        {showKnowledgeGraph && (
          <div
            className="border-t border-[#23262d] p-3"
            dangerouslySetInnerHTML={{ __html: result.knowledge_graph_svg }}
          />
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-sky-500/30 bg-sky-950/20 px-4 py-3.5">
        <div>
          <div className="text-sm font-semibold text-slate-100">
            Verified Zero-PHI Clinical DR RAG &amp; Triage Certificate
          </div>
          <div className="text-xs text-slate-400">
            Compiled directly in backend RAM via ReportLab without storing patient images.
          </div>
        </div>
        <button
          type="button"
          disabled={pdfLoading}
          onClick={onDownloadPdf}
          className="inline-flex items-center gap-2 rounded-lg bg-[#4f75ff] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#3e64ee] disabled:opacity-60"
        >
          <Download className="h-4 w-4" />
          {pdfLoading ? "Compiling PDF..." : "Download PDF Report"}
        </button>
      </div>
    </div>
  );
}
