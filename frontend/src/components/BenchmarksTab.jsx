import React from "react";
import { Award, Cpu, Database, ShieldCheck } from "lucide-react";

const DEFAULT_BENCHMARKS = [
  {
    backbone: "efficientnet_b0",
    label: "Hybrid EfficientNet-B0 + CBAM",
    params: "~4.0M",
    embedding_dim: 256,
    val_qwk: 0.8766,
    val_accuracy: 80.87,
    macro_f1: 0.688,
    best_epoch: "Epoch 16 / 20",
    tier: "Top Performer (Edge / Primary Care)",
  },
  {
    backbone: "densenet121",
    label: "Hybrid DenseNet121 + CBAM",
    params: "~7.0M",
    embedding_dim: 256,
    val_qwk: 0.8727,
    val_accuracy: 78.14,
    macro_f1: 0.6281,
    best_epoch: "Early Stop 17",
    tier: "Runner-Up (Hospital Workstation)",
  },
  {
    backbone: "resnet50",
    label: "Hybrid ResNet50 + CBAM",
    params: "~23.5M",
    embedding_dim: 256,
    val_qwk: 0.8588,
    val_accuracy: 74.86,
    macro_f1: 0.5814,
    best_epoch: "Early Stop 15",
    tier: "Verified Baseline (Secondary Audit)",
  },
];

export function BenchmarksTab({ benchmarks, vectorBackend, dbBackend }) {
  const rows = benchmarks && benchmarks.length > 0 ? benchmarks : DEFAULT_BENCHMARKS;

  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-[#23262d] bg-[#181a1e] p-4">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-sky-400">
            <Cpu className="h-4 w-4" /> Decoupled ML Backend
          </div>
          <h3 className="mt-1.5 text-sm font-bold text-slate-100">
            FastAPI + Docker + {dbBackend}
          </h3>
          <p className="mt-1 text-xs leading-relaxed text-slate-400">
            Hosts PyTorch Hybrid CNN-CBAM checkpoints, Ben Graham normalization, ReportLab PDF export, and Zero-PHI PostgreSQL telemetry.
          </p>
        </div>

        <div className="rounded-xl border border-[#23262d] bg-[#181a1e] p-4">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-emerald-400">
            <Database className="h-4 w-4" /> Dual Vector DB RAG
          </div>
          <h3 className="mt-1.5 text-sm font-bold text-slate-100">
            Active Store: {vectorBackend}
          </h3>
          <p className="mt-1 text-xs leading-relaxed text-slate-400">
            256-D L2-normalized retinal case matching combined with 12 authoritative ICDR, ETDRS, ADA, and PredictRx pharmacovigilance chunks.
          </p>
        </div>

        <div className="rounded-xl border border-[#23262d] bg-[#181a1e] p-4">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-amber-400">
            <ShieldCheck className="h-4 w-4" /> Responsible AI Gates
          </div>
          <h3 className="mt-1.5 text-sm font-bold text-slate-100">
            OOD Rejection + HITL Escalation
          </h3>
          <p className="mt-1 text-xs leading-relaxed text-slate-400">
            Rejects blurred/monochrome non-retinal uploads pre-inference, flags &lt;70% or VTDR (Grade ≥ 3) cases, and enforces Zero-PHI audits.
          </p>
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-[#23262d] bg-[#181a1e]">
        <div className="flex items-center gap-2 border-b border-[#23262d] px-5 py-3.5">
          <Award className="h-4 w-4 text-emerald-400" />
          <h3 className="text-sm font-bold text-slate-100">
            Empirical Hold-Out Validation Benchmarks (APTOS 2019 — 366 Validation Scans)
          </h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#23262d] bg-[#1c1e22] text-slate-400">
              <tr>
                <th className="px-4 py-3 font-semibold">Backbone Architecture</th>
                <th className="px-4 py-3 font-semibold">Params</th>
                <th className="px-4 py-3 font-semibold">Embedding</th>
                <th className="px-4 py-3 font-semibold">Hold-Out QWK</th>
                <th className="px-4 py-3 font-semibold">Val Accuracy</th>
                <th className="px-4 py-3 font-semibold">Macro F1</th>
                <th className="px-4 py-3 font-semibold">Best Epoch</th>
                <th className="px-4 py-3 font-semibold">Deployment Tier</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#23262d] text-slate-200">
              {rows.map((r, idx) => (
                <tr key={r.backbone} className="hover:bg-[#1c1e22]/60">
                  <td className="px-4 py-3 font-semibold text-slate-100">{r.label}</td>
                  <td className="px-4 py-3 font-mono text-slate-300">{r.params}</td>
                  <td className="px-4 py-3 font-mono text-sky-400">{r.embedding_dim}-D L2</td>
                  <td
                    className={`px-4 py-3 font-mono font-bold ${
                      idx === 0 ? "text-emerald-400" : idx === 1 ? "text-sky-400" : "text-slate-300"
                    }`}
                  >
                    {r.val_qwk.toFixed(4)}
                  </td>
                  <td className="px-4 py-3">{r.val_accuracy.toFixed(2)}%</td>
                  <td className="px-4 py-3 font-mono">{r.macro_f1.toFixed(4)}</td>
                  <td className="px-4 py-3 text-slate-400">{r.best_epoch}</td>
                  <td className="px-4 py-3 text-slate-300">{r.tier}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
