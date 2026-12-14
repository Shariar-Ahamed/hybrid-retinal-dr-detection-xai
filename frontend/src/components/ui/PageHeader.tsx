import React from "react";
import { Badge } from "@/components/ui/Badge";

export interface PageHeaderProps {
  title: string;
  description: string;
  badgeText?: string;
  actions?: React.ReactNode;
}

export function PageHeader({
  title,
  description,
  badgeText,
  actions,
}: PageHeaderProps) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-6 border-b border-[#E2E8F0]">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-[#0F172A]">
            {title}
          </h1>
          {badgeText && <Badge tone="warning">{badgeText}</Badge>}
        </div>
        <p className="mt-1 text-sm text-[#64748B]">{description}</p>
      </div>
      {actions && (
        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          {actions}
        </div>
      )}
    </div>
  );
}
