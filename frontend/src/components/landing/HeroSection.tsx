import React from "react";
import { ArrowRight, CheckCircle2, ShieldCheck, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { RetinalFundusIllustration } from "@/components/landing/RetinalFundusIllustration";

export interface HeroSectionProps {
  onStartAnalysis: () => void;
}

export function HeroSection({ onStartAnalysis }: HeroSectionProps) {
  return (
    <section
      id="top"
      className="relative overflow-hidden border-b border-[#E2E8F0] bg-white"
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-14 sm:py-20 lg:py-24">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          {/* Left Copy Column */}
          <div className="lg:col-span-6">
            <Badge tone="primary" className="mb-5">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Clinical Decision-Support Research Prototype
            </Badge>

            <h1 className="text-3xl sm:text-4xl lg:text-[2.5rem] font-extrabold tracking-tight text-[#0F172A] leading-[1.14]">
              RetinaRisk AI -{" "}
              <span className="text-[#2563EB]">
                Explainable Diabetic Retinopathy and CardioVascular Risk
              </span>{" "}
              Screening &amp; Triage
            </h1>

            <p className="mt-5 text-base sm:text-lg text-[#475569] leading-relaxed max-w-xl">
              An AI-assisted ophthalmology screening platform uniting Hybrid
              CNN-CBAM 5-stage ICDR grading, automated retinal quality gating,
              visual Grad-CAM attribution, and citation-grounded Clinical RAG
              for transparent triage support.
            </p>

            {/* Primary & Secondary CTAs */}
            <div className="mt-8 flex flex-col sm:flex-row items-stretch sm:items-center gap-3.5">
              <Button variant="primary" size="lg" onClick={onStartAnalysis}>
                Start Analysis
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
              <a
                href="#capabilities"
                className="inline-flex h-12 items-center justify-center gap-2 rounded-xl border border-[#E2E8F0] bg-white px-6 text-base font-semibold text-[#0F172A] hover:bg-[#F8FAFC] hover:border-[#CBD5E1] transition-colors"
              >
                Explore Features
              </a>
            </div>

            {/* Grounded Architecture Highlights (No Fake Clinical Claims) */}
            <div className="mt-8 pt-6 border-t border-[#E2E8F0] grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs sm:text-sm text-[#475569]">
              <div className="flex items-center gap-2">
                <CheckCircle2
                  className="h-4 w-4 text-[#10B981] shrink-0"
                  aria-hidden="true"
                />
                <span>5-Stage ICDR Scale</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2
                  className="h-4 w-4 text-[#10B981] shrink-0"
                  aria-hidden="true"
                />
                <span>Pre-Inference OOD Gate</span>
              </div>
              <div className="flex items-center gap-2">
                <ShieldCheck
                  className="h-4 w-4 text-[#2563EB] shrink-0"
                  aria-hidden="true"
                />
                <span>Human-in-the-Loop Gate</span>
              </div>
            </div>
          </div>

          {/* Right Workstation Visual Card */}
          <div className="lg:col-span-6">
            <Card padding="md" className="border-[#E2E8F0] shadow-md bg-[#F8FAFC]">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-3.5 mb-4 border-b border-[#E2E8F0]">
                <div>
                  <span className="block text-[11px] font-semibold uppercase tracking-wider text-[#2563EB]">
                    Workstation Preview
                  </span>
                  <span className="text-sm font-bold text-[#0F172A]">
                    Retinal Fundus &amp; Explainability View
                  </span>
                </div>
                <Badge tone="warning">UI Demonstration Visual</Badge>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-12 gap-4 items-center">
                <div className="sm:col-span-7">
                  <RetinalFundusIllustration heatmapOpacity={0.55} />
                </div>

                <div className="sm:col-span-5 space-y-2.5">
                  <div className="rounded-xl bg-white border border-[#E2E8F0] p-3">
                    <div className="text-[11px] font-medium text-[#64748B]">
                      OOD Quality Gate
                    </div>
                    <div className="mt-1 flex items-center justify-between">
                      <span className="text-xs font-bold text-[#0F172A]">
                        Fundus Checks
                      </span>
                      <Badge tone="success">Ready</Badge>
                    </div>
                  </div>

                  <div className="rounded-xl bg-white border border-[#E2E8F0] p-3">
                    <div className="text-[11px] font-medium text-[#64748B]">
                      Supported Backbones
                    </div>
                    <div className="mt-1 text-xs font-semibold text-[#0F172A]">
                      EfficientNet-B0 • DenseNet121 • ResNet50
                    </div>
                    <div className="mt-1 text-[11px] text-[#64748B]">
                      + CBAM Dual Attention
                    </div>
                  </div>

                  <div className="rounded-xl bg-white border border-[#E2E8F0] p-3">
                    <div className="text-[11px] font-medium text-[#64748B]">
                      Explainability Stack
                    </div>
                    <div className="mt-1 text-xs font-semibold text-[#0F172A]">
                      Grad-CAM UI + Clinical RAG
                    </div>
                    <div className="mt-1 text-[11px] text-[#64748B]">
                      Decision support only
                    </div>
                  </div>
                </div>
              </div>
            </Card>
          </div>
        </div>
      </div>
    </section>
  );
}
