"use client";

import React from "react";
import { useRouter } from "next/navigation";
import { Navbar } from "@/components/landing/Navbar";
import { HeroSection } from "@/components/landing/HeroSection";
import { OverviewAndCapabilities } from "@/components/landing/OverviewAndCapabilities";
import { WorkflowAndStages } from "@/components/landing/WorkflowAndStages";
import { ExplainabilityShowcase } from "@/components/landing/ExplainabilityShowcase";
import { ClinicalReviewAndTrust } from "@/components/landing/ClinicalReviewAndTrust";

export function LandingPageClient() {
  const router = useRouter();

  return (
    <div className="min-h-screen flex flex-col bg-[#F8FAFC] text-[#0F172A]">
      <Navbar />
      <main className="flex-1">
        <HeroSection onStartAnalysis={() => router.push("/analyze")} />
        <OverviewAndCapabilities />
        <WorkflowAndStages />
        <ExplainabilityShowcase />
        <ClinicalReviewAndTrust onStartAnalysis={() => router.push("/analyze")} />
      </main>
    </div>
  );
}
