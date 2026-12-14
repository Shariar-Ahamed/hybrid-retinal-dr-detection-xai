import React, { useMemo, useState } from "react";
import { HeartPulse, Sliders } from "lucide-react";

export function RiskSimulator({ gradeIdx, initialHba1c, initialYears, initialSbp }) {
  const [hba1c, setHba1c] = useState(initialHba1c || 7.5);
  const [years, setYears] = useState(initialYears || 5);
  const [sbp, setSbp] = useState(initialSbp || 130);

  const computed = useMemo(() => {
    const baseScores = { 0: 12, 1: 28, 2: 52, 3: 74, 4: 88 };
    let score = baseScores[gradeIdx] ?? 20;
    const modifiers = [];

    if (hba1c >= 9.0) {
      score += 10;
      modifiers.push(`Poor glycemic control (HbA1c ${hba1c.toFixed(1)}% ≥ 9.0%) — Pace HbA1c lowering`);
    } else if (hba1c >= 7.5) {
      score += 5;
      modifiers.push(`Suboptimal glycemic control (HbA1c ${hba1c.toFixed(1)}%)`);
    }

    if (years >= 15) {
      score += 6;
      modifiers.push(`Long diabetes duration (${years} yrs ≥ 15 yrs)`);
    } else if (years >= 10) {
      score += 3;
      modifiers.push(`Extended diabetes duration (${years} yrs)`);
    }

    if (sbp >= 160) {
      score += 8;
      modifiers.push(`Stage 2 hypertension risk (SBP ${sbp} mmHg)`);
    } else if (sbp >= 140) {
      score += 4;
      modifiers.push(`Elevated systolic BP (${sbp} mmHg)`);
    }

    score = Math.min(score, 99);

    let tier = "Low Baseline Risk";
    let color = "#22c55e";
    if (score >= 75) {
      tier = "Critical Complication Risk";
      color = "#ef4444";
    } else if (score >= 50) {
      tier = "Elevated Microvascular & CV Risk";
      color = "#f97316";
    } else if (score >= 30) {
      tier = "Moderate Monitoring Risk";
      color = "#eab308";
    }

    return { score, tier, color, modifiers };
  }, [gradeIdx, hba1c, years, sbp]);

  return (
    <div className="rounded-xl border border-[#23262d] bg-[#181a1e] p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#23262d] pb-2.5">
        <div className="flex items-center gap-2">
          <HeartPulse className="h-4 w-4 text-sky-400" />
          <span className="text-sm font-semibold text-slate-100">
            Live &ldquo;What-If&rdquo; PredictRx Systemic Risk Simulator
          </span>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full border border-[#2d3037] bg-[#1c1e22] px-2.5 py-0.5 text-[11px] text-slate-300">
          <Sliders className="h-3 w-3 text-sky-400" /> Instant Client-Side Stratification
        </span>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-lg border border-[#262930] bg-[#1c1e22] p-3">
          <div className="flex justify-between text-xs">
            <span className="text-slate-300">HbA1c (%)</span>
            <span className="font-mono font-bold text-sky-400">{hba1c.toFixed(1)}%</span>
          </div>
          <input
            type="range"
            min={4.5}
            max={14.0}
            step={0.1}
            value={hba1c}
            onChange={(e) => setHba1c(Number(e.target.value))}
            className="mt-2 h-1.5 w-full cursor-pointer accent-[#4f75ff]"
          />
        </div>

        <div className="rounded-lg border border-[#262930] bg-[#1c1e22] p-3">
          <div className="flex justify-between text-xs">
            <span className="text-slate-300">Diabetes Duration</span>
            <span className="font-mono font-bold text-sky-400">{years} yrs</span>
          </div>
          <input
            type="range"
            min={0}
            max={40}
            step={1}
            value={years}
            onChange={(e) => setYears(Number(e.target.value))}
            className="mt-2 h-1.5 w-full cursor-pointer accent-[#4f75ff]"
          />
        </div>

        <div className="rounded-lg border border-[#262930] bg-[#1c1e22] p-3">
          <div className="flex justify-between text-xs">
            <span className="text-slate-300">Systolic BP</span>
            <span className="font-mono font-bold text-sky-400">{sbp} mmHg</span>
          </div>
          <input
            type="range"
            min={90}
            max={210}
            step={5}
            value={sbp}
            onChange={(e) => setSbp(Number(e.target.value))}
            className="mt-2 h-1.5 w-full cursor-pointer accent-[#4f75ff]"
          />
        </div>
      </div>

      <div className="mt-3.5 flex flex-col justify-between gap-3 rounded-lg border border-[#262930] bg-[#141517] p-3 sm:flex-row sm:items-center">
        <div>
          <div className="text-[11px] uppercase tracking-wide text-slate-400">
            Simulated PredictRx Risk Index
          </div>
          <div className="mt-0.5 text-lg font-bold" style={{ color: computed.color }}>
            {computed.score}/100 — {computed.tier}
          </div>
        </div>
        <div className="flex-1 sm:max-w-md">
          <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#262930]">
            <div
              className="h-full rounded-full transition-all duration-200"
              style={{ width: `${computed.score}%`, backgroundColor: computed.color }}
            />
          </div>
          <p className="mt-1.5 text-[11px] text-slate-400">
            {computed.modifiers.length > 0
              ? computed.modifiers.join(" • ")
              : "No systemic risk escalation modifiers active under current thresholds."}
          </p>
        </div>
      </div>
    </div>
  );
}
