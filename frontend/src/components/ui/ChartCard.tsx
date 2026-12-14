import React from "react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

export interface ChartCardProps {
  title: string;
  subtitle?: string;
  badgeText?: string;
  children: React.ReactNode;
}

export function ChartCard({
  title,
  subtitle,
  badgeText,
  children,
}: ChartCardProps) {
  return (
    <Card padding="md" className="flex flex-col">
      <div className="flex flex-wrap items-start justify-between gap-2 pb-4 mb-4 border-b border-[#E2E8F0]">
        <div>
          <h2 className="text-base font-bold text-[#0F172A]">{title}</h2>
          {subtitle && (
            <p className="mt-0.5 text-xs text-[#64748B]">{subtitle}</p>
          )}
        </div>
        {badgeText && <Badge tone="neutral">{badgeText}</Badge>}
      </div>
      <div className="flex-1">{children}</div>
    </Card>
  );
}
