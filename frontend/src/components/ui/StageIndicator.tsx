import React from "react";
import type { IcdrGrade, SeverityTone } from "@/types/retinal";
import { Badge, type BadgeTone } from "@/components/ui/Badge";

const SEVERITY_TO_BADGE: Record<SeverityTone, BadgeTone> = {
  success: "success",
  info: "primary",
  warning: "warning",
  orange: "orange",
  danger: "danger",
};

export interface StageIndicatorProps {
  grade: IcdrGrade;
  label: string;
  tone: SeverityTone;
}

export function StageIndicator({ grade, label, tone }: StageIndicatorProps) {
  return (
    <Badge tone={SEVERITY_TO_BADGE[tone]}>
      <span className="font-mono">G{grade}</span>
      <span>•</span>
      <span>{label}</span>
    </Badge>
  );
}
