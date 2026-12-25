"use client";

import React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronDown, LogOut, Settings, User } from "lucide-react";
import { formatRoleLabel, useOptionalAuth } from "@/components/auth/AuthProvider";

export interface UserMenuProps {
  open: boolean;
  onToggle: () => void;
  onClose: () => void;
}

export function UserMenu({ open, onToggle, onClose }: UserMenuProps) {
  const router = useRouter();
  const auth = useOptionalAuth();
  const currentUser = auth?.user ?? null;

  const displayName = currentUser?.full_name ?? "Guest Session";
  const shortLabel =
    currentUser?.full_name.split(/\s+/)[0] ?? "Guest";
  const roleLabel =
    currentUser?.roles && currentUser.roles.length > 0
      ? currentUser.roles.map(formatRoleLabel).join(", ")
      : "Unauthenticated";
  const displayEmail = currentUser?.email ?? "Not signed in";

  const handleLogout = async () => {
    onClose();
    if (auth) {
      await auth.logout();
    }
    router.push("/login");
  };

  return (
    <div className="relative">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        aria-label={`${shortLabel} profile menu`}
        className="inline-flex items-center gap-2 rounded-xl border border-[#E2E8F0] bg-white px-2.5 py-1.5 text-sm hover:bg-[#F8FAFC] cursor-pointer"
      >
        <span className="inline-flex h-6 w-6 items-center justify-center rounded-lg bg-[#EFF6FF] text-[#2563EB]">
          <User className="h-3.5 w-3.5" aria-hidden="true" />
        </span>
        <span className="hidden sm:inline font-semibold text-[#0F172A] text-xs">
          {shortLabel}
        </span>
        <ChevronDown className="h-3.5 w-3.5 text-[#64748B]" aria-hidden="true" />
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-64 max-w-[calc(100vw-2rem)] rounded-2xl border border-[#E2E8F0] bg-white shadow-lg p-2 z-40">
          <div className="px-3 py-2 border-b border-[#E2E8F0] mb-1">
            <p className="text-xs font-bold text-[#0F172A] truncate">
              {displayName}
            </p>
            <p className="text-[11px] text-[#475569] truncate">
              {roleLabel}
            </p>
            <p className="text-[11px] text-[#64748B] truncate">
              {displayEmail}
            </p>
          </div>
          <Link
            href="/settings"
            onClick={onClose}
            className="flex items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-[#334155] hover:bg-[#F8FAFC]"
          >
            <Settings className="h-3.5 w-3.5" aria-hidden="true" />
            Profile &amp; Settings
          </Link>
          {currentUser ? (
            <button
              type="button"
              onClick={handleLogout}
              className="w-full flex items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-[#B91C1C] hover:bg-[#FEF2F2] cursor-pointer text-left"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              Sign Out
            </button>
          ) : (
            <Link
              href="/login"
              onClick={onClose}
              className="flex items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-[#2563EB] hover:bg-[#EFF6FF]"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              Sign In
            </Link>
          )}
        </div>
      )}
    </div>
  );
}
