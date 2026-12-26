"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronRight } from "lucide-react";

const SEGMENT_LABELS: Record<string, string> = {
  dashboard: "Dashboard",
  analyze: "Analyze Image",
  analysis: "Analysis Result",
  patients: "Patients",
  me: "My Profile",
  "medical-history": "Medical History",
  consents: "Consents",
  clinic: "Clinic Directory",
  history: "History",
  reports: "Reports",
  "knowledge-base": "Knowledge Base",
  settings: "Settings",
};

export function Breadcrumbs() {
  const pathname = usePathname();
  const segments = pathname.split("/").filter(Boolean);

  return (
    <nav
      aria-label="Breadcrumb"
      className="flex items-center gap-1.5 text-sm min-w-0"
    >
      <Link
        href="/dashboard"
        className="text-[#64748B] hover:text-[#2563EB] font-medium hidden sm:inline shrink-0"
      >
        RetinaRisk AI
      </Link>
      {segments.map((seg, idx) => {
        const label = SEGMENT_LABELS[seg] ?? seg;
        const isLast = idx === segments.length - 1;
        const href = `/${segments.slice(0, idx + 1).join("/")}`;
        return (
          <React.Fragment key={href}>
            <ChevronRight
              className="h-3.5 w-3.5 text-[#64748B] hidden sm:inline shrink-0"
              aria-hidden="true"
            />
            {isLast ? (
              <span className="font-bold text-[#0F172A] truncate">{label}</span>
            ) : (
              <Link
                href={href === "/analysis" ? "/history" : href}
                className="text-[#64748B] hover:text-[#2563EB] font-medium truncate"
              >
                {label}
              </Link>
            )}
          </React.Fragment>
        );
      })}
    </nav>
  );
}
