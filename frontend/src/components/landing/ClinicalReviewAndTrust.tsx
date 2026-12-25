import React from "react";
import {
  ArrowRight,
  CheckCircle2,
  Eye,
  Lock,
  ShieldCheck,
  Stethoscope,
  UserCheck,
} from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { SectionHeader } from "@/components/ui/SectionHeader";
import { NAV_LINKS } from "@/mock-data/landing";

export interface ClinicalReviewAndTrustProps {
  onStartAnalysis: () => void;
}

export function ClinicalReviewAndTrust({
  onStartAnalysis,
}: ClinicalReviewAndTrustProps) {
  return (
    <>
      {/* 10. Human-in-the-Loop Clinical Review */}
      <section
        id="hitl"
        className="scroll-mt-20 py-16 sm:py-20 bg-white border-y border-[#E2E8F0]"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <SectionHeader
            eyebrow="Human-in-the-Loop Review"
            title="Designed to assist clinicians, never replace them"
            description="Mandatory escalation triggers route uncertain predictions and sight-threatening grades directly to an attending ophthalmologist for confirmation or amendment."
          />

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <Card className="bg-[#F8FAFC]">
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-white border border-[#E2E8F0] text-[#F59E0B] mb-4">
                <UserCheck className="h-5 w-5" aria-hidden="true" />
              </div>
              <h3 className="text-base font-bold text-[#0F172A]">
                Confidence Escalation Gate
              </h3>
              <p className="mt-2 text-sm text-[#64748B] leading-relaxed">
                Any prediction below the 70% softmax confidence threshold
                automatically raises a mandatory manual grading flag for
                specialist review.
              </p>
            </Card>

            <Card className="bg-[#F8FAFC]">
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-white border border-[#E2E8F0] text-[#EF4444] mb-4">
                <Stethoscope className="h-5 w-5" aria-hidden="true" />
              </div>
              <h3 className="text-base font-bold text-[#0F172A]">
                Urgent VTDR Priority Routing
              </h3>
              <p className="mt-2 text-sm text-[#64748B] leading-relaxed">
                Severe NPDR (Grade 3) and Proliferative DR (Grade 4) trigger
                immediate specialist escalation alerts and recommended referral
                timelines.
              </p>
            </Card>

            <Card className="bg-[#F8FAFC]">
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-white border border-[#E2E8F0] text-[#10B981] mb-4">
                <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
              </div>
              <h3 className="text-base font-bold text-[#0F172A]">
                Clinician Sign-Off &amp; Audit
              </h3>
              <p className="mt-2 text-sm text-[#64748B] leading-relaxed">
                Reports reserve explicit Confirmed / Amended verification status
                and attending specialist attribution before clinical action.
              </p>
            </Card>
          </div>
        </div>
      </section>

      {/* 11. Trust, Privacy & Safety Information */}
      <section id="safety" className="scroll-mt-20 py-16 sm:py-20 bg-[#F8FAFC]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
            <div className="lg:col-span-6">
              <Badge tone="success" className="mb-3">
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Trust, Privacy &amp; Safety
              </Badge>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#0F172A]">
                Strict safety boundaries from input validation to output review
              </h2>
              <p className="mt-3 text-base text-[#64748B] leading-relaxed">
                PredictRX Retina is developed as an AI-assisted screening and
                triage decision-support prototype. It enforces explicit quality
                and checkpoint readiness gates rather than failing silently.
              </p>

              <div className="mt-6 space-y-3.5">
                <div className="flex items-start gap-3">
                  <Lock
                    className="h-5 w-5 text-[#2563EB] shrink-0 mt-0.5"
                    aria-hidden="true"
                  />
                  <div>
                    <div className="text-sm font-bold text-[#0F172A]">
                      No Silent Untrained Weight Fallbacks
                    </div>
                    <p className="text-sm text-[#64748B]">
                      The FastAPI backend service refuses inference if trained
                      checkpoints are missing or corrupted, preventing random
                      predictions from reaching clinicians.
                    </p>
                  </div>
                </div>

                <div className="flex items-start gap-3">
                  <ShieldCheck
                    className="h-5 w-5 text-[#10B981] shrink-0 mt-0.5"
                    aria-hidden="true"
                  />
                  <div>
                    <div className="text-sm font-bold text-[#0F172A]">
                      Pre-Inference OOD &amp; Blur Rejection
                    </div>
                    <p className="text-sm text-[#64748B]">
                      Non-retinal uploads, grayscale images, underexposed scans,
                      and out-of-focus frames are flagged before grading.
                    </p>
                  </div>
                </div>
              </div>
            </div>

            <div className="lg:col-span-6">
              <Card padding="lg" className="border-[#E2E8F0]">
                <div className="text-xs font-bold uppercase tracking-wider text-[#B45309] mb-2">
                  Medical &amp; Research Disclaimer
                </div>
                <h3 className="text-lg font-bold text-[#0F172A]">
                  Decision-Support Prototype — Not a Diagnostic Device
                </h3>
                <p className="mt-3 text-sm text-[#475569] leading-relaxed">
                  PredictRX Retina is not a certified medical device and does not
                  provide a definitive medical diagnosis. All severity grades,
                  attention visualizations, guideline excerpts, and systemic
                  risk indicators must be independently verified by a qualified
                  ophthalmologist or retina specialist prior to any clinical or
                  therapeutic decision.
                </p>
                <div className="mt-5 pt-4 border-t border-[#E2E8F0] flex flex-wrap gap-2">
                  <Badge tone="neutral">Frontend Demo Mode</Badge>
                  <Badge tone="primary">Zero External API Calls</Badge>
                  <Badge tone="success">Ophthalmologist Sign-Off Required</Badge>
                </div>
              </Card>
            </div>
          </div>
        </div>
      </section>

      {/* 12. Final CTA Section */}
      <section className="py-16 sm:py-20 bg-white border-t border-[#E2E8F0]">
        <div className="mx-auto max-w-5xl px-4 sm:px-6 lg:px-8">
          <div className="rounded-3xl bg-[#0F172A] px-6 py-10 sm:px-12 sm:py-14 text-center text-white shadow-lg">
            <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold border mb-4 bg-[#1E293B] text-[#BFDBFE] border-[#334155]">
              PredictRX Retina Workspace
            </span>
            <h2 className="text-2xl sm:text-3xl font-bold tracking-tight">
              Ready to explore the clinical screening workflow?
            </h2>
            <p className="mt-3 mx-auto max-w-2xl text-sm sm:text-base text-[#CBD5E1] leading-relaxed">
              Preview the next-stage retinal upload, quality verification,
              explainability, and clinical review workspace designed for
              ophthalmology screening teams.
            </p>
            <div className="mt-7 flex flex-col sm:flex-row items-center justify-center gap-3">
              <Button variant="primary" size="lg" onClick={onStartAnalysis}>
                Start Analysis
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
              <a
                href="#icdr-scale"
                className="inline-flex h-12 items-center justify-center rounded-xl border border-[#334155] bg-[#1E293B] px-6 text-base font-semibold text-white hover:bg-[#334155] transition-colors"
              >
                Review ICDR Protocol
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* 13. Complete Footer */}
      <footer className="border-t border-[#E2E8F0] bg-[#F8FAFC]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-12">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-8 pb-8 border-b border-[#E2E8F0]">
            <div className="md:col-span-5">
              <div className="flex items-center gap-2.5">
                <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-[#2563EB] text-white">
                  <Eye className="h-5 w-5" aria-hidden="true" />
                </span>
                <div>
                  <span className="block text-base font-bold text-[#0F172A]">
                    PredictRX Retina
                  </span>
                  <span className="block text-xs text-[#64748B]">
                    RetinaCare AI • HealthSphere AI Prototype
                  </span>
                </div>
              </div>
              <p className="mt-3 text-sm text-[#64748B] leading-relaxed max-w-sm">
                Explainable AI decision-support interface for 5-stage ICDR
                diabetic retinopathy screening, quality gating, and grounded
                clinical guideline triage.
              </p>
            </div>

            <div className="md:col-span-4">
              <div className="text-xs font-bold uppercase tracking-wider text-[#0F172A] mb-3">
                Navigation
              </div>
              <ul className="grid grid-cols-2 gap-2 text-sm text-[#64748B]">
                {NAV_LINKS.map((link) => (
                  <li key={link.href}>
                    <a
                      href={link.href}
                      className="hover:text-[#2563EB] transition-colors"
                    >
                      {link.label}
                    </a>
                  </li>
                ))}
              </ul>
            </div>

            <div className="md:col-span-3">
              <div className="text-xs font-bold uppercase tracking-wider text-[#0F172A] mb-3">
                System Modules
              </div>
              <ul className="space-y-2 text-sm text-[#64748B]">
                <li>Hybrid CNN-CBAM Classifier</li>
                <li>Fundus OOD Quality Gate</li>
                <li>Grad-CAM Visual Attribution UI</li>
                <li>Clinical Guideline RAG</li>
              </ul>
            </div>
          </div>

          <div className="pt-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-xs text-[#64748B]">
            <p>
              © 2026 PredictRX Retina. Research and clinical decision-support
              prototype — not for standalone clinical diagnosis.
            </p>
            <span className="font-mono text-[11px] px-2.5 py-1 rounded-md bg-white border border-[#E2E8F0] text-[#475569]">
              Frontend Foundation • Phase 1 Homepage
            </span>
          </div>
        </div>
      </footer>
    </>
  );
}
