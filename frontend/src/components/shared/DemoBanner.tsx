import React from "react";
import { AlertTriangle } from "lucide-react";

export interface DemoBannerProps {
  title?: string;
  message: string;
}

export function DemoBanner({
  title = "Demonstration Data — Not an Actual AI Prediction",
  message,
}: DemoBannerProps) {
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-[#FDE68A] bg-[#FFFBEB] px-4 py-3 text-sm text-[#92400E]">
      <AlertTriangle
        className="h-5 w-5 text-[#F59E0B] shrink-0 mt-0.5"
        aria-hidden="true"
      />
      <div>
        <span className="font-bold text-[#78350F]">{title}: </span>
        <span>{message}</span>
      </div>
    </div>
  );
}
