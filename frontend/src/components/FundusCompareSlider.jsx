import React, { useState } from "react";
import { MoveHorizontal, ZoomIn, ZoomOut } from "lucide-react";

export function FundusCompareSlider({ originalB64, benGrahamB64 }) {
  const [splitPct, setSplitPct] = useState(50);
  const [zoomed, setZoomed] = useState(false);

  return (
    <div className="rounded-xl border border-[#23262d] bg-[#181a1e] p-3.5">
      <div className="mb-2.5 flex items-center justify-between">
        <div>
          <span className="text-xs font-semibold text-slate-100">
            Retinal Lens Inspector: Original vs. Ben Graham Normalized
          </span>
          <p className="text-[11px] text-slate-400">
            Slide to compare raw fundus chrominance with Gaussian-normalized microaneurysm/exudate contrast.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setZoomed((z) => !z)}
          className="inline-flex items-center gap-1 rounded-md border border-[#2d3037] bg-[#1c1e22] px-2.5 py-1 text-xs font-medium text-slate-300 hover:border-sky-500/50 hover:text-sky-300"
        >
          {zoomed ? <ZoomOut className="h-3.5 w-3.5" /> : <ZoomIn className="h-3.5 w-3.5" />}
          {zoomed ? "1x View" : "1.5x Zoom"}
        </button>
      </div>

      <div className="relative mx-auto aspect-square max-h-[300px] w-full overflow-hidden rounded-lg border border-[#2d3037] bg-black select-none">
        <img
          src={benGrahamB64}
          alt="Ben Graham Normalized Fundus"
          className={`h-full w-full object-contain transition-transform duration-200 ${
            zoomed ? "scale-150" : "scale-100"
          }`}
        />

        <div
          className="absolute inset-0 overflow-hidden"
          style={{ clipPath: `inset(0 ${100 - splitPct}% 0 0)` }}
        >
          <img
            src={originalB64}
            alt="Original Retinal Fundus"
            className={`h-full w-full object-contain transition-transform duration-200 ${
              zoomed ? "scale-150" : "scale-100"
            }`}
          />
        </div>

        <div
          className="pointer-events-none absolute bottom-0 top-0 w-0.5 bg-sky-400 shadow-[0_0_8px_rgba(56,189,248,0.8)]"
          style={{ left: `${splitPct}%` }}
        >
          <div className="absolute left-1/2 top-1/2 flex h-7 w-7 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-sky-300 bg-[#141517]/90 text-sky-300 shadow-lg">
            <MoveHorizontal className="h-3.5 w-3.5" />
          </div>
        </div>

        <span className="pointer-events-none absolute left-2 top-2 rounded bg-black/70 px-2 py-0.5 text-[10px] font-semibold text-slate-200">
          Original RGB
        </span>
        <span className="pointer-events-none absolute right-2 top-2 rounded border border-sky-500/30 bg-sky-950/85 px-2 py-0.5 text-[10px] font-semibold text-sky-300">
          Ben Graham Normalized
        </span>
      </div>

      <div className="mt-2.5 flex items-center gap-3">
        <span className="text-[11px] font-medium text-slate-400">Original</span>
        <input
          type="range"
          min={0}
          max={100}
          value={splitPct}
          onChange={(e) => setSplitPct(Number(e.target.value))}
          aria-label="Compare Original and Ben Graham Image"
          className="h-1.5 flex-1 cursor-pointer accent-[#4f75ff]"
        />
        <span className="text-[11px] font-medium text-sky-400">Normalized</span>
      </div>
    </div>
  );
}
