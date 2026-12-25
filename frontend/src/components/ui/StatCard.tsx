import React from "react";
import { Card } from "@/components/ui/Card";

export interface StatCardProps {
  label: string;
  value: string | number;
  sublabel?: string;
  icon: React.ReactNode;
  accent?: "primary" | "success" | "warning" | "danger";
}

const ACCENT_BG = {
  primary: "bg-[#EFF6FF] text-[#2563EB]",
  success: "bg-[#ECFDF5] text-[#10B981]",
  warning: "bg-[#FFFBEB] text-[#F59E0B]",
  danger: "bg-[#FEF2F2] text-[#EF4444]",
};

export function StatCard({
  label,
  value,
  sublabel,
  icon,
  accent = "primary",
}: StatCardProps) {
  return (
    <Card padding="md" className="flex items-start justify-between gap-4">
      <div className="min-w-0">
        <p className="text-xs font-semibold uppercase tracking-wide text-[#64748B]">
          {label}
        </p>
        <p className="mt-2 text-2xl sm:text-[1.7rem] font-bold text-[#0F172A] tracking-tight">
          {value}
        </p>
        {sublabel && (
          <p className="mt-1 text-xs text-[#64748B] truncate">{sublabel}</p>
        )}
      </div>
      <span
        className={`inline-flex h-10 w-10 items-center justify-center rounded-xl shrink-0 ${ACCENT_BG[accent]}`}
      >
        {icon}
      </span>
    </Card>
  );
}
