import React from "react";
import { AlertCircle } from "lucide-react";
import { Card } from "@/components/ui/Card";

export interface ErrorStateProps {
  title: string;
  description: string;
  action?: React.ReactNode;
}

export function ErrorState({ title, description, action }: ErrorStateProps) {
  return (
    <Card padding="lg" className="border-[#FECACA] bg-[#FEF2F2]/60 text-center">
      <div className="mx-auto inline-flex h-11 w-11 items-center justify-center rounded-2xl bg-[#FEE2E2] text-[#EF4444] mb-3">
        <AlertCircle className="h-6 w-6" aria-hidden="true" />
      </div>
      <h3 className="text-base font-bold text-[#991B1B]">{title}</h3>
      <p className="mt-1.5 mx-auto max-w-md text-sm text-[#B91C1C]">
        {description}
      </p>
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </Card>
  );
}
