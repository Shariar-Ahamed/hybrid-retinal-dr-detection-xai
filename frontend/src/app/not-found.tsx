import React from "react";
import Link from "next/link";
import { ArrowLeft, SearchX } from "lucide-react";
import { Card } from "@/components/ui/Card";

export default function NotFoundPage() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-[#F8FAFC] px-4">
      <Card padding="lg" className="max-w-md w-full text-center">
        <div className="mx-auto inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-[#EFF6FF] text-[#2563EB] mb-4">
          <SearchX className="h-6 w-6" aria-hidden="true" />
        </div>
        <h1 className="text-xl font-bold text-[#0F172A]">Page Not Found</h1>
        <p className="mt-2 text-sm text-[#64748B]">
          The requested PredictRX Retina route could not be found.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link
            href="/"
            className="inline-flex h-10 items-center gap-2 rounded-xl border border-[#E2E8F0] bg-white px-4 text-sm font-semibold text-[#0F172A] hover:bg-[#F8FAFC]"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Home
          </Link>
          <Link
            href="/dashboard"
            className="inline-flex h-10 items-center rounded-xl bg-[#2563EB] px-4 text-sm font-semibold text-white hover:bg-[#1D4ED8]"
          >
            Go to Dashboard
          </Link>
        </div>
      </Card>
    </div>
  );
}
