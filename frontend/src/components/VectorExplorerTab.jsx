import React, { useState } from "react";
import { Loader2, Search } from "lucide-react";
import { queryRagExplorer } from "../api.js";

const GRADE_OPTIONS = [
  { value: 0, label: "Grade 0: No DR" },
  { value: 1, label: "Grade 1: Mild NPDR" },
  { value: 2, label: "Grade 2: Moderate NPDR" },
  { value: 3, label: "Grade 3: Severe NPDR" },
  { value: 4, label: "Grade 4: Proliferative DR" },
];

export function VectorExplorerTab() {
  const [grade, setGrade] = useState(2);
  const [hba1c, setHba1c] = useState(8.5);
  const [years, setYears] = useState(10);
  const [sbp, setSbp] = useState(145);
  const [question, setQuestion] = useState(
    "What medication safeguards apply when lowering HbA1c rapidly or treating macular edema risk?"
  );
  const [geminiKey, setGeminiKey] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [qaResult, setQaResult] = useState(null);

  async function handleQuery(e) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await queryRagExplorer({
        question,
        grade,
        hba1c,
        diabetesYears: years,
        systolicBp: sbp,
        geminiApiKey: geminiKey,
      });
      setQaResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to query Clinical Vector DB.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={handleQuery}
        className="space-y-4 rounded-xl border border-[#23262d] bg-[#181a1e] p-5"
      >
        <div>
          <h2 className="text-base font-bold text-slate-100">
            Clinical Vector Database, RAG Q&amp;A &amp; Knowledge Graph Explorer
          </h2>
          <p className="mt-0.5 text-xs text-slate-400">
            Simulate clinical parameters without uploading a fundus image to query ICDR, ADA, and PredictRx protocols directly.
          </p>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="block text-xs text-slate-300">
            <span className="mb-1 block font-medium text-slate-400">ICDR Severity Context</span>
            <select
              value={grade}
              onChange={(e) => setGrade(Number(e.target.value))}
              className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-3 py-2 text-xs text-slate-100 outline-none focus:border-[#4f75ff]"
            >
              {GRADE_OPTIONS.map((g) => (
                <option key={g.value} value={g.value}>
                  {g.label}
                </option>
              ))}
            </select>
          </label>

          <label className="block text-xs text-slate-300">
            <span className="mb-1 block font-medium text-slate-400">Simulated HbA1c (%)</span>
            <input
              type="number"
              step="0.1"
              value={hba1c}
              onChange={(e) => setHba1c(Number(e.target.value))}
              className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-3 py-2 text-xs text-slate-100 outline-none focus:border-[#4f75ff]"
            />
          </label>

          <label className="block text-xs text-slate-300">
            <span className="mb-1 block font-medium text-slate-400">Diabetes Duration (yrs)</span>
            <input
              type="number"
              value={years}
              onChange={(e) => setYears(Number(e.target.value))}
              className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-3 py-2 text-xs text-slate-100 outline-none focus:border-[#4f75ff]"
            />
          </label>

          <label className="block text-xs text-slate-300">
            <span className="mb-1 block font-medium text-slate-400">Systolic BP (mmHg)</span>
            <input
              type="number"
              value={sbp}
              onChange={(e) => setSbp(Number(e.target.value))}
              className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-3 py-2 text-xs text-slate-100 outline-none focus:border-[#4f75ff]"
            />
          </label>
        </div>

        <label className="block text-xs text-slate-300">
          <span className="mb-1 block font-medium text-slate-400">
            Clinical, Triage, or Pharmacovigilance Query
          </span>
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            required
            className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-3 py-2.5 text-xs text-slate-100 outline-none focus:border-[#4f75ff]"
          />
        </label>

        <div className="flex flex-wrap items-end justify-between gap-3">
          <label className="block flex-1 min-w-[220px] text-xs text-slate-300">
            <span className="mb-1 block font-medium text-slate-400">
              Optional Gemini API Key (Blank = Local Grounded RAG)
            </span>
            <input
              type="password"
              placeholder="AIza..."
              value={geminiKey}
              onChange={(e) => setGeminiKey(e.target.value)}
              className="w-full rounded-lg border border-[#2d3037] bg-[#141517] px-3 py-2 text-xs text-slate-100 outline-none focus:border-[#4f75ff]"
            />
          </label>

          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg bg-[#4f75ff] px-5 py-2.5 text-xs font-semibold text-white transition hover:bg-[#3d63ee] disabled:opacity-60"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            {loading ? "Querying Vector DB..." : "Query Clinical Vector DB"}
          </button>
        </div>
      </form>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-xs text-red-300">
          {error}
        </div>
      )}

      {qaResult && (
        <div className="space-y-4">
          <div className="rounded-xl border border-[#23262d] bg-[#181a1e] p-5">
            <div className="mb-2 text-[11px] font-bold uppercase tracking-wider text-sky-400">
              {qaResult.mode} • Risk Score: {qaResult.risk_profile.risk_score}/100 ({qaResult.risk_profile.risk_tier})
            </div>
            <p className="text-sm leading-relaxed text-slate-100">{qaResult.answer}</p>

            <div className="mt-4 text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Retrieved Evidence Chunks
            </div>
            <div className="mt-2 space-y-2.5">
              {qaResult.chunks.map((c) => (
                <div
                  key={c.doc_id}
                  className="rounded-lg border border-[#262930] border-l-4 border-l-sky-400 bg-[#1c1e22] p-3"
                >
                  <div className="flex justify-between text-xs">
                    <strong className="text-slate-100">
                      [{c.doc_id}] {c.title}
                    </strong>
                    <span className="text-sky-300">Cosine: {c.relevance_score.toFixed(3)}</span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-400">
                    {c.source} • {c.category}
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-slate-300">{c.content}</p>
                </div>
              ))}
            </div>
          </div>

          <div
            className="rounded-xl border border-[#23262d] bg-[#181a1e] p-3"
            dangerouslySetInnerHTML={{ __html: qaResult.knowledge_graph_svg }}
          />
        </div>
      )}
    </div>
  );
}
