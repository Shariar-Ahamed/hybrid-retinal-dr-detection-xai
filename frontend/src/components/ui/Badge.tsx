import React from "react";

export type BadgeTone = "neutral" | "primary" | "success" | "warning" | "orange" | "danger";

export interface BadgeProps {
  children: React.ReactNode;
  tone?: BadgeTone;
  className?: string;
}

const TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: "bg-[#F1F5F9] text-[#475569] border-[#E2E8F0]",
  primary: "bg-[#EFF6FF] text-[#1D4ED8] border-[#BFDBFE]",
  success: "bg-[#ECFDF5] text-[#047857] border-[#A7F3D0]",
  warning: "bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]",
  orange: "bg-[#FFF7ED] text-[#C2410C] border-[#FED7AA]",
  danger: "bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]",
};

export function Badge({ children, tone = "neutral", className = "" }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center justify-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border whitespace-normal sm:whitespace-nowrap max-w-full text-center ${TONE_CLASSES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}
