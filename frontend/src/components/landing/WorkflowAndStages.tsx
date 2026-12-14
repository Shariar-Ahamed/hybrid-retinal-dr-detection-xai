"use client";

import React, { useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Clock } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { SectionHeader } from "@/components/ui/SectionHeader";
import { StageIndicator } from "@/components/ui/StageIndicator";
import { ICDR_STAGES } from "@/constants/icdr";
import { WORKFLOW_STEPS } from "@/mock-data/landing";
import type { IcdrGrade } from "@/types/retinal";

export function WorkflowAndStages() {
  const [selectedGrade, setSelectedGrade] = useState<IcdrGrade>(2);
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const activeStage =
    ICDR_STAGES.find((stage) => stage.grade === selectedGrade) ?? ICDR_STAGES[0];

  const handleStageKeyDown = (
    event: React.KeyboardEvent<HTMLButtonElement>,
    idx: number
  ) => {
    let nextIdx: number | null = null;
    if (event.key === "ArrowRight") nextIdx = (idx + 1) % ICDR_STAGES.length;
    else if (event.key === "ArrowLeft")
      nextIdx = (idx - 1 + ICDR_STAGES.length) % ICDR_STAGES.length;
    else if (event.key === "Home") nextIdx = 0;
    else if (event.key === "End") nextIdx = ICDR_STAGES.length - 1;
    if (nextIdx !== null) {
      event.preventDefault();
      setSelectedGrade(ICDR_STAGES[nextIdx].grade);
      tabRefs.current[nextIdx]?.focus();
    }
  };

  return (
    <>
      {/* 5. How PredictRX Retina Works */}
      <section id="workflow" className="scroll-mt-20 py-16 sm:py-20 bg-[#F8FAFC]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <SectionHeader
            eyebrow="How It Works"
            title="Four-step clinical screening workflow"
            description="Designed to separate input validation, neural grading, visual explainability, and specialist oversight into clear, auditable steps."
          />

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
            {WORKFLOW_STEPS.map((item) => (
              <Card key={item.step} className="flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between gap-2 mb-4">
                    <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-[#EFF6FF] text-xs font-bold font-mono text-[#2563EB] border border-[#BFDBFE]">
                      {item.step}
                    </span>
                    <Badge tone="neutral">{item.tag}</Badge>
                  </div>
                  <h3 className="text-base font-bold text-[#0F172A]">
                    {item.title}
                  </h3>
                  <p className="mt-2 text-sm text-[#64748B] leading-relaxed">
                    {item.description}
                  </p>
                </div>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* 6. Five-Stage Diabetic Retinopathy Classification */}
      <section
        id="icdr-scale"
        className="scroll-mt-20 py-16 sm:py-20 bg-white border-y border-[#E2E8F0]"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <SectionHeader
            eyebrow="ICDR Severity Classification"
            title="Five-stage diabetic retinopathy triage protocol"
            description="Select any stage along the International Clinical Diabetic Retinopathy (ICDR) scale to inspect retinal biomarkers, referral urgency, and documented safeguards."
          />

          {/* Interactive 5-Stage Selector Tabs */}
          <div
            role="tablist"
            aria-label="ICDR Severity Stages"
            className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 mb-6"
          >
            {ICDR_STAGES.map((stage, idx) => {
              const isSelected = stage.grade === selectedGrade;
              return (
                <button
                  key={stage.grade}
                  ref={(el) => {
                    tabRefs.current[idx] = el;
                  }}
                  id={`icdr-tab-${stage.grade}`}
                  role="tab"
                  type="button"
                  aria-selected={isSelected}
                  aria-controls="icdr-tabpanel"
                  tabIndex={isSelected ? 0 : -1}
                  onClick={() => setSelectedGrade(stage.grade)}
                  onKeyDown={(e) => handleStageKeyDown(e, idx)}
                  className={`text-left rounded-xl p-3.5 border transition-all cursor-pointer ${
                    isSelected
                      ? "bg-[#EFF6FF] border-[#2563EB] shadow-sm"
                      : "bg-[#F8FAFC] border-[#E2E8F0] hover:bg-white hover:border-[#CBD5E1]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <span className="text-xs font-bold font-mono text-[#2563EB]">
                      Grade {stage.grade}
                    </span>
                    <span className="text-[11px] font-medium text-[#475569]">
                      {stage.vtdr
                        ? "VTDR"
                        : stage.referableDr
                          ? "Referable"
                          : "Monitor"}
                    </span>
                  </div>
                  <div className="text-sm font-bold text-[#0F172A]">
                    {stage.shortName}
                  </div>
                </button>
              );
            })}
          </div>

          {/* Active Stage Details Card */}
          <div
            id="icdr-tabpanel"
            role="tabpanel"
            aria-labelledby={`icdr-tab-${activeStage.grade}`}
          >
          <Card padding="lg" className="bg-[#F8FAFC]">
            <div className="flex flex-wrap items-center justify-between gap-3 pb-5 border-b border-[#E2E8F0]">
              <div>
                <div className="flex flex-wrap items-center gap-2.5">
                  <StageIndicator
                    grade={activeStage.grade}
                    label={activeStage.name}
                    tone={activeStage.tone}
                  />
                  <Badge tone={activeStage.vtdr ? "danger" : activeStage.referableDr ? "warning" : "success"}>
                    {activeStage.triagePriority}
                  </Badge>
                </div>
                <h3 className="mt-2.5 text-xl font-bold text-[#0F172A]">
                  {activeStage.code}: {activeStage.name}
                </h3>
              </div>

              <div className="inline-flex items-center gap-2 rounded-xl bg-white border border-[#E2E8F0] px-3.5 py-2 text-sm">
                <Clock className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
                <span className="font-semibold text-[#0F172A]">
                  {activeStage.referralWindow}
                </span>
              </div>
            </div>

            <div className="mt-6 grid grid-cols-1 md:grid-cols-3 gap-5">
              <div className="rounded-xl bg-white border border-[#E2E8F0] p-4">
                <div className="text-xs font-semibold uppercase tracking-wider text-[#64748B] mb-2">
                  Retinal Biomarkers
                </div>
                <ul className="space-y-2 text-sm text-[#334155]">
                  {activeStage.biomarkers.map((bm) => (
                    <li key={bm} className="flex items-start gap-2">
                      <CheckCircle2
                        className="h-4 w-4 text-[#2563EB] shrink-0 mt-0.5"
                        aria-hidden="true"
                      />
                      <span>{bm}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="rounded-xl bg-white border border-[#E2E8F0] p-4">
                <div className="text-xs font-semibold uppercase tracking-wider text-[#64748B] mb-2">
                  Recommended Clinical Action
                </div>
                <p className="text-sm text-[#334155] leading-relaxed">
                  {activeStage.clinicalAction}
                </p>
              </div>

              <div className="rounded-xl bg-white border border-[#E2E8F0] p-4">
                <div className="text-xs font-semibold uppercase tracking-wider text-[#64748B] mb-2">
                  PredictRX Safeguard Note
                </div>
                <div className="flex items-start gap-2 text-sm text-[#334155] leading-relaxed">
                  <AlertTriangle
                    className="h-4 w-4 text-[#F59E0B] shrink-0 mt-0.5"
                    aria-hidden="true"
                  />
                  <span>{activeStage.safeguardNote}</span>
                </div>
              </div>
            </div>
          </Card>
          </div>
        </div>
      </section>
    </>
  );
}
