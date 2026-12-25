"use client";

import React from "react";
import { Bell } from "lucide-react";
import { MOCK_NOTIFICATIONS } from "@/mock-data/workspace";

export interface NotificationMenuProps {
  open: boolean;
  onToggle: () => void;
  onClose: () => void;
}

export function NotificationMenu({
  open,
  onToggle,
  onClose,
}: NotificationMenuProps) {
  return (
    <div className="relative">
      <button
        type="button"
        onClick={onToggle}
        aria-label="Toggle notifications"
        aria-expanded={open}
        className="relative inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[#E2E8F0] bg-white text-[#475569] hover:bg-[#F8FAFC] hover:text-[#0F172A] cursor-pointer"
      >
        <Bell className="h-4 w-4" aria-hidden="true" />
        <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-[#2563EB]" />
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 max-w-[90vw] rounded-2xl border border-[#E2E8F0] bg-white shadow-lg p-3 z-40">
          <div className="flex items-center justify-between pb-2 mb-2 border-b border-[#E2E8F0]">
            <span className="text-xs font-bold uppercase tracking-wider text-[#0F172A]">
              Notifications (Sample)
            </span>
            <button
              type="button"
              onClick={onClose}
              className="text-xs font-semibold text-[#2563EB] hover:underline cursor-pointer"
            >
              Close
            </button>
          </div>
          <div className="space-y-2">
            {MOCK_NOTIFICATIONS.map((item) => (
              <div
                key={item.id}
                className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-2.5"
              >
                <p className="text-xs font-medium text-[#0F172A]">
                  {item.title}
                </p>
                <p className="mt-1 text-[11px] text-[#64748B]">{item.time}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
