import React from "react";

export interface ConfidenceBarProps {
  label: string;
  value: number;
  tone?: "primary" | "success" | "warning" | "orange" | "danger";
  highlight?: boolean;
}

const BAR_COLORS = {
  primary: "bg-[#2563EB]",
  success: "bg-[#10B981]",
  warning: "bg-[#F59E0B]",
  orange: "bg-[#EA580C]",
  danger: "bg-[#EF4444]",
};

export function ConfidenceBar({
  label,
  value,
  tone = "primary",
  highlight = false,
}: ConfidenceBarProps) {
  const clamped = Math.max(0, Math.min(100, value));

  return (
    <div>
      <div className="flex items-center justify-between text-xs mb-1.5">
        <span
          className={
            highlight ? "font-bold text-[#0F172A]" : "font-medium text-[#475569]"
          }
        >
          {label}
        </span>
        <span className="font-mono font-semibold text-[#0F172A]">
          {clamped.toFixed(1)}%
        </span>
      </div>
      <div className="h-2 w-full rounded-full bg-[#E2E8F0] overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-300 ${BAR_COLORS[tone]}`}
          style={{ width: `${clamped}%` }}
        />
      </div>
    </div>
  );
}
