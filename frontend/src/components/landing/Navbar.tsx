"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Eye, Menu, X } from "lucide-react";
import { NAV_LINKS } from "@/mock-data/landing";

export function Navbar() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 w-full bg-white/90 backdrop-blur-md border-b border-[#E2E8F0]">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex h-16 items-center justify-between gap-4">
          <Link
            href="/"
            className="flex items-center gap-2.5 text-[#0F172A] shrink-0"
          >
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-[#2563EB] text-white shadow-sm">
              <Eye className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="leading-tight">
              <span className="block text-base font-bold tracking-tight text-[#0F172A]">
                RetinaRisk <span className="text-[#2563EB]">AI</span>
              </span>
              <span className="hidden sm:block text-[11px] font-medium text-[#64748B]">
                Clinical Screening Platform
              </span>
            </div>
          </Link>

          <nav
            aria-label="Primary navigation"
            className="hidden lg:flex items-center gap-6"
          >
            {NAV_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="text-sm font-medium text-[#475569] hover:text-[#2563EB] transition-colors whitespace-nowrap"
              >
                {link.label}
              </a>
            ))}
          </nav>

          <div className="hidden md:flex items-center gap-2.5 shrink-0">
            <Link
              href="/login"
              className="inline-flex h-9 items-center justify-center rounded-lg px-3.5 text-sm font-semibold text-[#475569] hover:bg-[#F1F5F9] hover:text-[#0F172A] transition-colors"
            >
              Sign In
            </Link>
            <Link
              href="/dashboard"
              className="inline-flex h-9 items-center justify-center rounded-lg border border-[#E2E8F0] bg-white px-3.5 text-sm font-semibold text-[#0F172A] hover:bg-[#F8FAFC] transition-colors"
            >
              Dashboard
            </Link>
            <Link
              href="/analyze"
              className="inline-flex h-9 items-center justify-center rounded-lg bg-[#2563EB] px-3.5 text-sm font-semibold text-white hover:bg-[#1D4ED8] shadow-sm transition-colors"
            >
              Start Analysis
            </Link>
          </div>

          <button
            type="button"
            className="inline-flex lg:hidden h-10 w-10 items-center justify-center rounded-xl border border-[#E2E8F0] bg-white text-[#0F172A] hover:bg-[#F8FAFC] cursor-pointer"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="lg:hidden border-t border-[#E2E8F0] bg-white px-4 py-4 space-y-3">
          <nav aria-label="Mobile navigation" className="flex flex-col gap-1">
            {NAV_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-xl px-3 py-2.5 text-sm font-medium text-[#334155] hover:bg-[#F8FAFC] hover:text-[#2563EB]"
              >
                {link.label}
              </a>
            ))}
          </nav>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-2 border-t border-[#E2E8F0]">
            <Link
              href="/login"
              onClick={() => setMobileOpen(false)}
              className="inline-flex h-10 items-center justify-center rounded-xl border border-[#E2E8F0] bg-white text-sm font-semibold text-[#0F172A]"
            >
              Sign In
            </Link>
            <Link
              href="/dashboard"
              onClick={() => setMobileOpen(false)}
              className="inline-flex h-10 items-center justify-center rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] text-sm font-semibold text-[#0F172A]"
            >
              Dashboard
            </Link>
            <Link
              href="/analyze"
              onClick={() => setMobileOpen(false)}
              className="inline-flex h-10 items-center justify-center rounded-xl bg-[#2563EB] text-sm font-semibold text-white"
            >
              Start Analysis
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
