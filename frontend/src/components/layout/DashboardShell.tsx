"use client";

import React, { Suspense, useState } from "react";
import { Sidebar } from "@/components/layout/Sidebar";
import { Topbar } from "@/components/layout/Topbar";

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen flex bg-[#F8FAFC] text-[#0F172A]">
      <Suspense
        fallback={
          <aside className="hidden lg:block w-64 shrink-0 bg-white border-r border-[#E2E8F0]" />
        }
      >
        <Sidebar
          collapsed={collapsed}
          onToggleCollapse={() => setCollapsed((prev) => !prev)}
          mobileOpen={mobileOpen}
          onCloseMobile={() => setMobileOpen(false)}
        />
      </Suspense>
      <div className="flex-1 flex flex-col min-w-0">
        <Suspense
          fallback={
            <header className="h-16 bg-white border-b border-[#E2E8F0]" />
          }
        >
          <Topbar
            mobileMenuOpen={mobileOpen}
            onOpenMobileMenu={() => setMobileOpen(true)}
          />
        </Suspense>
        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}

export { DashboardShell as DashboardLayout };
