import React from "react";
import {
  Activity,
  BookOpen,
  Cpu,
  Eye,
  FileSearch,
  Layers,
  ScanEye,
  ShieldAlert,
} from "lucide-react";
import { Card } from "@/components/ui/Card";
import { SectionHeader } from "@/components/ui/SectionHeader";

const CAPABILITIES = [
  {
    icon: ShieldAlert,
    title: "Pre-Inference Fundus OOD Gate",
    description:
      "Detects flat contrast, underexposure, monochrome uploads, non-fundus color spectra, and severe blur before any model inference runs.",
  },
  {
    icon: Cpu,
    title: "Hybrid CNN-CBAM Backbones",
    description:
      "Supports EfficientNet-B0, DenseNet121, and ResNet50 augmented with sequential Channel and 7×7 Spatial Attention (CBAM).",
  },
  {
    icon: Layers,
    title: "5-Stage ICDR Severity Grading",
    description:
      "Structures screening outputs across Grades 0–4 to distinguish routine follow-up from Referable DR and urgent Vision-Threatening DR.",
  },
  {
    icon: ScanEye,
    title: "Grad-CAM Spatial Attribution",
    description:
      "Designed to overlay class-discriminative attention maps onto retinal quadrants with adjustable opacity and side-by-side comparison.",
  },
  {
    icon: BookOpen,
    title: "Clinical Guideline RAG",
    description:
      "Grounds triage summaries and clinician Q&A in structured ophthalmology, cardiovascular, and pharmacovigilance reference excerpts.",
  },
  {
    icon: FileSearch,
    title: "256-D Case Discovery & Review",
    description:
      "Pairs 256-dimensional retinal embeddings with structured clinical safeguards and ophthalmologist review sign-off workflows.",
  },
];

export function OverviewAndCapabilities() {
  return (
    <>
      {/* 3. Product Overview */}
      <section id="overview" className="scroll-mt-20 py-16 sm:py-20 bg-[#F8FAFC]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <SectionHeader
            eyebrow="Product Overview"
            title="Closing the gap between retinal screening and specialist care"
            description="Diabetic retinopathy often progresses silently until vision is threatened. PredictRX Retina organizes image validation, severity staging, and guideline-backed context into a single clinician-first screening workflow."
          />

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <Card>
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#EFF6FF] text-[#2563EB] mb-4">
                <Eye className="h-5 w-5" aria-hidden="true" />
              </div>
              <h3 className="text-lg font-bold text-[#0F172A]">
                Structured Screening Triage
              </h3>
              <p className="mt-2 text-sm text-[#64748B] leading-relaxed">
                Flags Referable DR (Grade ≥ 2) and Vision-Threatening DR
                (Grade ≥ 3) clearly so clinics can prioritize urgent retina
                referrals rather than leaving high-risk scans in generic queues.
              </p>
            </Card>

            <Card>
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#ECFDF5] text-[#10B981] mb-4">
                <Activity className="h-5 w-5" aria-hidden="true" />
              </div>
              <h3 className="text-lg font-bold text-[#0F172A]">
                Retinal-Systemic Context
              </h3>
              <p className="mt-2 text-sm text-[#64748B] leading-relaxed">
                Connects ICDR severity stages with documented clinical notes on
                HbA1c pacing, thiazolidinedione macular edema caution, and
                cardiovascular or renal follow-up checks.
              </p>
            </Card>

            <Card>
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#FFFBEB] text-[#F59E0B] mb-4">
                <ShieldAlert className="h-5 w-5" aria-hidden="true" />
              </div>
              <h3 className="text-lg font-bold text-[#0F172A]">
                Safeguard-First Design
              </h3>
              <p className="mt-2 text-sm text-[#64748B] leading-relaxed">
                Enforces quality gating before inference, blocks unverified
                checkpoint fallbacks in the backend, and requires qualified
                ophthalmologist review for every screening output.
              </p>
            </Card>
          </div>
        </div>
      </section>

      {/* 4. AI Capabilities */}
      <section
        id="capabilities"
        className="scroll-mt-20 py-16 sm:py-20 bg-white border-y border-[#E2E8F0]"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <SectionHeader
            eyebrow="AI Capabilities"
            title="Modular architecture built for clinical transparency"
            description="Every stage of the pipeline is decoupled into verifiable components—from input quality screening to explainable severity attribution."
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {CAPABILITIES.map((cap) => {
              const Icon = cap.icon;
              return (
                <Card
                  key={cap.title}
                  className="hover:border-[#CBD5E1] transition-colors"
                >
                  <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[#F1F5F9] text-[#2563EB] mb-4">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <h3 className="text-base font-bold text-[#0F172A]">
                    {cap.title}
                  </h3>
                  <p className="mt-2 text-sm text-[#64748B] leading-relaxed">
                    {cap.description}
                  </p>
                </Card>
              );
            })}
          </div>
        </div>
      </section>
    </>
  );
}
