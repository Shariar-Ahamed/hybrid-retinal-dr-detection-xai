"use client";

import React, { useState } from "react";
import { ChartCard } from "@/components/ui/ChartCard";
import { DASHBOARD_STAGE_COLORS } from "@/mock-data/dashboard";
import type { IcdrStageInfo } from "@/types/retinal";

export interface DrDistributionBin {
  stage: IcdrStageInfo;
  count: number;
  pct: number;
}

export interface DrDistributionChartProps {
  bins: DrDistributionBin[];
  title?: string;
  subtitle?: string;
  badgeText?: string;
}

export function DrDistributionChart({
  bins,
  title = "DR Classification Distribution (5-Stage ICDR)",
  subtitle = "Hover, focus, or click any bar to inspect session stage distribution",
  badgeText = "Session Data",
}: DrDistributionChartProps) {
  const [hoveredGrade, setHoveredGrade] = useState<number | null>(null);
  const [pinnedGrade, setPinnedGrade] = useState<number | null>(null);
  const activeGrade = hoveredGrade ?? pinnedGrade;
  const maxCount = Math.max(1, ...bins.map((b) => b.count));

  return (
    <ChartCard title={title} subtitle={subtitle} badgeText={badgeText}>
      <div className="space-y-4">
        <div
          className="grid grid-cols-5 gap-2 sm:gap-4 items-end h-52 pt-12 pb-2 px-1"
          role="region"
          aria-label="Bar chart of 5-stage ICDR distribution"
        >
          {bins.map(({ stage, count, pct }) => {
            const heightPct =
              count > 0 ? Math.max(16, (count / maxCount) * 100) : 6;
            const color = DASHBOARD_STAGE_COLORS[stage.grade];
            const isActive = activeGrade === stage.grade;

            return (
              <div
                key={stage.grade}
                className="relative flex flex-col items-center justify-end h-full"
              >
                {isActive && (
                  <div
                    role="tooltip"
                    className="absolute -top-2 z-20 w-40 rounded-xl bg-[#0F172A] px-3 py-2 text-left text-white shadow-lg pointer-events-none"
                  >
                    <div className="text-[11px] font-bold">
                      G{stage.grade}: {stage.shortName}
                    </div>
                    <div className="mt-0.5 text-[11px] text-[#CBD5E1]">
                      {count} scan{count === 1 ? "" : "s"} ({pct.toFixed(1)}%)
                    </div>
                    <div className="mt-0.5 text-[10px] text-[#93C5FD]">
                      {stage.triagePriority}
                    </div>
                  </div>
                )}

                <span className="mb-1.5 font-mono text-xs font-bold text-[#0F172A]">
                  {count}
                </span>

                <button
                  type="button"
                  onMouseEnter={() => setHoveredGrade(stage.grade)}
                  onMouseLeave={() => setHoveredGrade(null)}
                  onFocus={() => setHoveredGrade(stage.grade)}
                  onBlur={() => setHoveredGrade(null)}
                  onClick={() =>
                    setPinnedGrade((prev) =>
                      prev === stage.grade ? null : stage.grade
                    )
                  }
                  aria-label={`Grade ${stage.grade} ${stage.name}: ${count} scans (${pct.toFixed(1)}%)`}
                  className="w-full max-w-[44px] rounded-t-xl transition-all duration-200 cursor-pointer focus:outline-none"
                  style={{
                    height: `${heightPct}%`,
                    backgroundColor: color,
                    opacity: activeGrade === null || isActive ? 1 : 0.65,
                  }}
                />
              </div>
            );
          })}
        </div>

        <div className="grid grid-cols-5 gap-2 sm:gap-4 border-t border-[#E2E8F0] pt-3 text-center">
          {bins.map(({ stage, pct }) => (
            <div key={stage.grade} className="min-w-0">
              <div className="font-mono text-[11px] font-bold text-[#0F172A]">
                G{stage.grade}
              </div>
              <div className="text-[11px] font-medium text-[#64748B] truncate">
                {stage.shortName}
              </div>
              <div className="text-[10px] font-mono text-[#64748B]">
                {pct.toFixed(0)}%
              </div>
            </div>
          ))}
        </div>
      </div>
    </ChartCard>
  );
}
