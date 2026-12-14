import React from "react";
import { Loader2 } from "lucide-react";
import { Card } from "@/components/ui/Card";

export interface LoadingStateProps {
  title?: string;
  description?: string;
}

export function LoadingState({
  title = "Loading workspace data...",
  description = "Preparing local demonstration records.",
}: LoadingStateProps) {
  return (
    <Card padding="lg" className="text-center">
      <Loader2
        className="mx-auto h-8 w-8 animate-spin text-[#2563EB]"
        aria-hidden="true"
      />
      <h3 className="mt-3 text-base font-bold text-[#0F172A]">{title}</h3>
      <p className="mt-1 text-sm text-[#64748B]">{description}</p>
    </Card>
  );
}
