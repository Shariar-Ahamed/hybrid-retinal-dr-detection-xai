"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { FileCheck2, FileHeart, User } from "lucide-react";

const PATIENT_LINKS = [
  { href: "/patients/me", label: "My Profile", icon: User },
  {
    href: "/patients/me/medical-history",
    label: "Medical History",
    icon: FileHeart,
  },
  {
    href: "/patients/me/consents",
    label: "Consents",
    icon: FileCheck2,
  },
];

export function PatientPortalNav() {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Patient self-service sections"
      className="flex flex-wrap gap-2 border-b border-[#E2E8F0] pb-3"
    >
      {PATIENT_LINKS.map((item) => {
        const Icon = item.icon;
        const active = pathname === item.href;
        return (
          <Link
            key={item.href}
            href={item.href}
            className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold border transition-colors ${
              active
                ? "bg-[#EFF6FF] text-[#1D4ED8] border-[#BFDBFE]"
                : "bg-white text-[#475569] border-[#E2E8F0] hover:bg-[#F8FAFC] hover:text-[#0F172A]"
            }`}
          >
            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
