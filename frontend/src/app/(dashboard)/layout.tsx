import React, { Suspense } from "react";
import { ProtectedDashboardGate } from "@/components/auth/AuthProvider";
import { DashboardShell } from "@/components/layout/DashboardShell";

export const instant = false;

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen flex items-center justify-center bg-[#F8FAFC] px-4 text-sm font-semibold text-[#475569]">
          Loading workspace...
        </div>
      }
    >
      <ProtectedDashboardGate>
        <DashboardShell>{children}</DashboardShell>
      </ProtectedDashboardGate>
    </Suspense>
  );
}
