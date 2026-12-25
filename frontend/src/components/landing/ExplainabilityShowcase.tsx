"use client";

import React, { useState } from "react";
import { BookOpen, FileText, Layers, Search, SlidersHorizontal } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { SectionHeader } from "@/components/ui/SectionHeader";
import { StageIndicator } from "@/components/ui/StageIndicator";
import { RetinalFundusIllustration } from "@/components/landing/RetinalFundusIllustration";
import { RAG_DEMO_QUERIES, SIMILAR_CASE_DEMOS } from "@/mock-data/landing";

type GradCamViewMode = "overlay" | "side-by-side" | "original";

export function ExplainabilityShowcase() {
  const [viewMode, setViewMode] = useState<GradCamViewMode>("overlay");
  const [opacity, setOpacity] = useState<number>(65);
  const [selectedQueryId, setSelectedQueryId] = useState<string>(
    RAG_DEMO_QUERIES[0].id
  );

  const activeRag =
    RAG_DEMO_QUERIES.find((item) => item.id === selectedQueryId) ??
    RAG_DEMO_QUERIES[0];

  return (
    <>
      {/* 7. Explainable AI & Grad-CAM Showcase */}
      <section id="gradcam" className="scroll-mt-20 py-16 sm:py-20 bg-[#F8FAFC]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <SectionHeader
            eyebrow="Explainable AI & Grad-CAM"
            title="Inspect where attention concentrates on the retinal field"
            description="Clinicians need more than a grade label. The planned Grad-CAM service pairs CNN-CBAM feature maps with an interactive opacity and side-by-side comparison inspector."
          />

          <Card padding="lg">
            <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 pb-5 mb-6 border-b border-[#E2E8F0]">
              <div className="flex flex-wrap items-center gap-2.5">
                <Badge tone="warning">Illustrative UI Mockup</Badge>
                <span className="text-sm font-medium text-[#64748B]">
                  Not a live model output — Grad-CAM backend integration follows in the next phase
                </span>
              </div>

              {/* View Mode Switcher */}
              <div className="inline-flex flex-wrap max-w-full rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-1 self-start">
                {(
                  [
                    { id: "overlay", label: "Overlay View" },
                    { id: "side-by-side", label: "Side-by-Side" },
                    { id: "original", label: "Original Scan" },
                  ] as const
                ).map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setViewMode(tab.id)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                      viewMode === tab.id
                        ? "bg-white text-[#0F172A] shadow-xs border border-[#E2E8F0]"
                        : "text-[#64748B] hover:text-[#0F172A]"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
              <div className="lg:col-span-7">
                {viewMode === "side-by-side" ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <RetinalFundusIllustration heatmapOpacity={0} />
                      <p className="mt-2 text-center text-xs font-medium text-[#64748B]">
                        Original Fundus Illustration
                      </p>
                    </div>
                    <div>
                      <RetinalFundusIllustration
                        heatmapOpacity={opacity / 100}
                      />
                      <p className="mt-2 text-center text-xs font-medium text-[#64748B]">
                        Illustrative Attention Overlay ({opacity}%)
                      </p>
                    </div>
                  </div>
                ) : (
                  <div>
                    <RetinalFundusIllustration
                      heatmapOpacity={
                        viewMode === "original" ? 0 : opacity / 100
                      }
                    />
                    <p className="mt-2 text-center text-xs font-medium text-[#64748B]">
                      {viewMode === "original"
                        ? "Original Retinal Fundus Illustration (Overlay Hidden)"
                        : `Illustrative Grad-CAM Attention Overlay (${opacity}% Opacity)`}
                    </p>
                  </div>
                )}
              </div>

              <div className="lg:col-span-5 space-y-5">
                <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4">
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <label
                      htmlFor="gradcam-opacity-slider"
                      className="inline-flex items-center gap-2 text-sm font-bold text-[#0F172A]"
                    >
                      <SlidersHorizontal
                        className="h-4 w-4 text-[#2563EB]"
                        aria-hidden="true"
                      />
                      Heatmap Opacity Control
                    </label>
                    <span className="font-mono text-xs font-semibold text-[#2563EB]">
                      {viewMode === "original" ? 0 : opacity}%
                    </span>
                  </div>
                  <input
                    id="gradcam-opacity-slider"
                    type="range"
                    min={0}
                    max={100}
                    value={viewMode === "original" ? 0 : opacity}
                    disabled={viewMode === "original"}
                    onChange={(event) => setOpacity(Number(event.target.value))}
                    className="w-full accent-[#2563EB] cursor-pointer disabled:opacity-40"
                  />
                  <div className="mt-1.5 flex justify-between text-[11px] text-[#64748B]">
                    <span>0% (Fundus Only)</span>
                    <span>100% (Full Overlay)</span>
                  </div>
                </div>

                <div className="space-y-3 text-sm text-[#475569]">
                  <div className="flex items-start gap-3">
                    <Layers
                      className="h-4 w-4 text-[#2563EB] shrink-0 mt-1"
                      aria-hidden="true"
                    />
                    <p>
                      <strong className="text-[#0F172A]">
                        CBAM-Refined Spatial Focus:
                      </strong>{" "}
                      Hooks into the final convolutional and spatial attention
                      layers of <code className="font-mono text-xs">HybridDRPredictor</code>{" "}
                      without altering trained classification weights.
                    </p>
                  </div>
                  <div className="flex items-start gap-3">
                    <Search
                      className="h-4 w-4 text-[#2563EB] shrink-0 mt-1"
                      aria-hidden="true"
                    />
                    <p>
                      <strong className="text-[#0F172A]">
                        Honest Explainability:
                      </strong>{" "}
                      Attention heatmaps support clinician localization of
                      macular, arcade, and quadrant lesions—they do not replace
                      dilated fundus examination.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </Card>
        </div>
      </section>

      {/* 8. Clinical RAG & Evidence-Based Insights */}
      <section
        id="clinical-rag"
        className="scroll-mt-20 py-16 sm:py-20 bg-white border-y border-[#E2E8F0]"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <SectionHeader
            eyebrow="Clinical Guideline RAG"
            title="Citation-grounded ophthalmology & medication insights"
            description="Explore how PredictRX Retina surfaces structured guideline excerpts from ICDR, ETDRS, ADA, and PredictRx pharmacovigilance references alongside safety disclaimers."
          />

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Left Query Selector */}
            <div className="lg:col-span-5 space-y-3">
              {RAG_DEMO_QUERIES.map((query) => {
                const isActive = query.id === selectedQueryId;
                return (
                  <button
                    key={query.id}
                    type="button"
                    onClick={() => setSelectedQueryId(query.id)}
                    className={`w-full text-left rounded-2xl border p-4 transition-all cursor-pointer ${
                      isActive
                        ? "bg-[#EFF6FF] border-[#2563EB] shadow-xs"
                        : "bg-[#F8FAFC] border-[#E2E8F0] hover:bg-white hover:border-[#CBD5E1]"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="text-xs font-bold uppercase tracking-wide text-[#2563EB]">
                        {query.label}
                      </span>
                      <span className="font-mono text-[11px] text-[#475569]">
                        [{query.docId}]
                      </span>
                    </div>
                    <p className="text-sm font-semibold text-[#0F172A]">
                      {query.question}
                    </p>
                  </button>
                );
              })}
            </div>

            {/* Right Retrieved Evidence Preview */}
            <div className="lg:col-span-7">
              <Card padding="lg" className="bg-[#F8FAFC]">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-[#E2E8F0]">
                  <div className="flex items-center gap-2">
                    <BookOpen
                      className="h-4 w-4 text-[#2563EB]"
                      aria-hidden="true"
                    />
                    <span className="text-sm font-bold text-[#0F172A]">
                      Retrieved Guideline Reference
                    </span>
                  </div>
                  <Badge tone="primary">{activeRag.relevanceLabel}</Badge>
                </div>

                <div className="mt-4 rounded-xl bg-white border border-[#E2E8F0] p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-[#2563EB]">
                      [{activeRag.docId}]
                    </span>
                    <span className="text-xs text-[#64748B]">
                      {activeRag.source}
                    </span>
                  </div>
                  <h3 className="mt-2 text-base font-bold text-[#0F172A]">
                    {activeRag.title}
                  </h3>
                  <p className="mt-2.5 text-sm text-[#334155] leading-relaxed">
                    {activeRag.excerpt}
                  </p>
                </div>

                <p className="mt-4 text-xs text-[#64748B] leading-relaxed">
                  <strong>Safety Disclaimer:</strong> Displayed excerpts are
                  demonstration previews derived from the repository&apos;s
                  curated guideline corpus. The upgraded hybrid BM25 + dense
                  retrieval and citation verification service will connect in a
                  subsequent backend phase.
                </p>
              </Card>
            </div>
          </div>
        </div>
      </section>

      {/* 9. Similar Retinal Case Discovery */}
      <section id="similar-cases" className="scroll-mt-20 py-16 sm:py-20 bg-[#F8FAFC]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <SectionHeader
            eyebrow="Visual Case Discovery"
            title="256-D retinal embedding comparison cards"
            description="Designed to surface visually comparable reference cases alongside lesion summaries and clinical outcomes—without substituting synthetic cards for real patient records."
          />

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {SIMILAR_CASE_DEMOS.map((item) => (
              <Card key={item.id} className="flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <span className="font-mono text-xs font-bold text-[#0F172A]">
                      {item.id}
                    </span>
                    <Badge tone="neutral">{item.verifiedLabel}</Badge>
                  </div>

                  <div className="rounded-xl bg-[#F1F5F9] border border-[#E2E8F0] p-3 mb-4 flex items-center justify-between">
                    <div className="flex items-center gap-2 text-xs font-medium text-[#475569]">
                      <FileText className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
                      <span>Reference Thumbnail Placeholder</span>
                    </div>
                  </div>

                  <div className="mb-3">
                    <StageIndicator
                      grade={item.grade}
                      label={item.gradeName}
                      tone={
                        item.grade === 3
                          ? "orange"
                          : item.grade === 2
                            ? "warning"
                            : "info"
                      }
                    />
                  </div>

                  <p className="text-sm text-[#334155] leading-relaxed">
                    <strong className="text-[#0F172A]">Lesion Pattern:</strong>{" "}
                    {item.lesionSummary}
                  </p>
                </div>

                <div className="mt-4 pt-3.5 border-t border-[#E2E8F0] flex items-center justify-between text-xs text-[#64748B]">
                  <span>{item.outcomeSummary}</span>
                </div>
              </Card>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}
