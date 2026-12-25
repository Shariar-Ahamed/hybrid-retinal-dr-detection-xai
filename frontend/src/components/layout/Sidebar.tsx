"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Eye,
  FileBarChart,
  History,
  LayoutDashboard,
  ScanEye,
  Settings,
  Users,
  X,
} from "lucide-react";
import { MobileNavigation } from "@/components/layout/MobileNavigation";

export interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  matchPrefixes?: string[];
}

export const DASHBOARD_NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  {
    label: "Analyze Image",
    href: "/analyze",
    icon: ScanEye,
    matchPrefixes: ["/analyze", "/analysis"],
  },
  {
    label: "Patients",
    href: "/patients",
    icon: Users,
    matchPrefixes: ["/patients"],
  },
  { label: "History", href: "/history", icon: History },
  { label: "Reports", href: "/reports", icon: FileBarChart },
  { label: "Knowledge Base", href: "/knowledge-base", icon: BookOpen },
  { label: "Settings", href: "/settings", icon: Settings },
];

export interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const pathname = usePathname();

  const isActive = (item: NavItem) => {
    if (pathname === item.href) return true;
    if (item.matchPrefixes) {
      return item.matchPrefixes.some((prefix) => pathname.startsWith(prefix));
    }
    return false;
  };

  const navContent = (isMobile: boolean) => {
    const isCollapsedDesktop = collapsed && !isMobile;
    return (
    <div className="flex h-full flex-col justify-between bg-white border-r border-[#E2E8F0]">
      <div>
        <div
          className={`flex h-16 items-center border-b border-[#E2E8F0] ${
            isCollapsedDesktop ? "justify-center px-2" : "justify-between px-4"
          }`}
        >
          <Link
            href="/"
            className="flex items-center gap-2.5 min-w-0"
            onClick={isMobile ? onCloseMobile : undefined}
          >
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-[#2563EB] text-white shrink-0">
              <Eye className="h-5 w-5" aria-hidden="true" />
            </span>
            {!isCollapsedDesktop && (
              <div className="min-w-0">
                <span className="block text-sm font-bold text-[#0F172A] truncate">
                  PredictRX <span className="text-[#2563EB]">Retina</span>
                </span>
                <span className="block text-[11px] text-[#64748B] truncate">
                  Clinical Screening UI
                </span>
              </div>
            )}
          </Link>

          {isMobile ? (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close sidebar"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[#64748B] hover:bg-[#F1F5F9] cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          ) : !isCollapsedDesktop ? (
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label="Collapse sidebar"
              className="hidden lg:inline-flex h-7 w-7 items-center justify-center rounded-lg border border-[#E2E8F0] text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#0F172A] cursor-pointer shrink-0"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
          ) : null}
        </div>

        {isCollapsedDesktop && (
          <div className="px-3 pt-3">
            <button
              type="button"
              onClick={onToggleCollapse}
              aria-label="Expand sidebar"
              title="Expand sidebar"
              className="hidden lg:flex w-full h-8 items-center justify-center rounded-xl border border-[#E2E8F0] text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#0F172A] cursor-pointer"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        )}

        <nav aria-label="Dashboard navigation" className="p-3 space-y-1">
          {DASHBOARD_NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = isActive(item);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={isMobile ? onCloseMobile : undefined}
                title={isCollapsedDesktop ? item.label : undefined}
                className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition-colors ${
                  active
                    ? "bg-[#EFF6FF] text-[#1D4ED8]"
                    : "text-[#475569] hover:bg-[#F8FAFC] hover:text-[#0F172A]"
                } ${isCollapsedDesktop ? "justify-center px-2" : ""}`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!isCollapsedDesktop && (
                  <span className="truncate">{item.label}</span>
                )}
              </Link>
            );
          })}
        </nav>
      </div>

      {!isCollapsedDesktop && (
        <div className="p-3 m-3 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0]">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#2563EB]">
            FastAPI Workspace
          </div>
          <p className="mt-1 text-xs text-[#64748B] leading-relaxed">
            Cookie authentication, patient consent &amp; AI screening backed by FastAPI.
          </p>
        </div>
      )}
    </div>
    );
  };

  return (
    <>
      <aside
        className={`hidden lg:block shrink-0 transition-all duration-200 ${
          collapsed ? "w-20" : "w-64"
        }`}
      >
        <div className="sticky top-0 h-screen">{navContent(false)}</div>
      </aside>

      <MobileNavigation open={mobileOpen} onClose={onCloseMobile}>
        {navContent(true)}
      </MobileNavigation>
    </>
  );
}
