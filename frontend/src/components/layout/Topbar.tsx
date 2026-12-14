"use client";

import React, { useEffect, useRef, useState } from "react";
import { Menu } from "lucide-react";
import { formatRoleLabel, useOptionalAuth } from "@/components/auth/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { Breadcrumbs } from "@/components/layout/Breadcrumbs";
import { NotificationMenu } from "@/components/layout/NotificationMenu";
import { UserMenu } from "@/components/layout/UserMenu";

export interface TopbarProps {
  mobileMenuOpen?: boolean;
  onOpenMobileMenu: () => void;
}

export function Topbar({
  mobileMenuOpen = false,
  onOpenMobileMenu,
}: TopbarProps) {
  const auth = useOptionalAuth();
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const menusContainerRef = useRef<HTMLDivElement | null>(null);
  const activeRoleLabel = auth?.user?.roles?.[0]
    ? formatRoleLabel(auth.user.roles[0])
    : null;

  useEffect(() => {
    if (!notifOpen && !profileOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setNotifOpen(false);
        setProfileOpen(false);
      }
    };
    const onPointerDown = (event: MouseEvent) => {
      if (
        menusContainerRef.current &&
        event.target instanceof Node &&
        !menusContainerRef.current.contains(event.target)
      ) {
        setNotifOpen(false);
        setProfileOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("mousedown", onPointerDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("mousedown", onPointerDown);
    };
  }, [notifOpen, profileOpen]);

  return (
    <header className="sticky top-0 z-30 h-16 bg-white/95 backdrop-blur-md border-b border-[#E2E8F0] px-4 sm:px-6 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open sidebar navigation"
          aria-expanded={mobileMenuOpen}
          aria-controls="mobile-sidebar-drawer"
          className="inline-flex lg:hidden h-9 w-9 items-center justify-center rounded-xl border border-[#E2E8F0] bg-white text-[#0F172A] hover:bg-[#F8FAFC] cursor-pointer"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>

        <Breadcrumbs />
      </div>

      <div ref={menusContainerRef} className="flex items-center gap-2.5 shrink-0">
        {auth?.status === "authenticated" ? (
          <Badge tone="success" className="max-md:hidden">
            {activeRoleLabel || "Authenticated"}
          </Badge>
        ) : (
          <Badge tone="neutral" className="max-md:hidden">
            Session Preview
          </Badge>
        )}

        <NotificationMenu
          open={notifOpen}
          onToggle={() => {
            setNotifOpen((prev) => !prev);
            setProfileOpen(false);
          }}
          onClose={() => setNotifOpen(false)}
        />

        <UserMenu
          open={profileOpen}
          onToggle={() => {
            setProfileOpen((prev) => !prev);
            setNotifOpen(false);
          }}
          onClose={() => setProfileOpen(false)}
        />
      </div>
    </header>
  );
}
