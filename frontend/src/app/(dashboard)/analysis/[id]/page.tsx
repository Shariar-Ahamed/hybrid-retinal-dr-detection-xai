"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  ExternalLink,
  FileDown,
  FileText,
  ImageOff,
  Loader2,
  Send,
  ShieldAlert,
  SlidersHorizontal,
  UserCheck,
} from "lucide-react";
import { CarotidMarkerCard } from "@/components/analysis/CarotidMarkerCard";
import { PersistedAnalysisView } from "@/components/analysis/PersistedAnalysisView";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ConfidenceBar } from "@/components/ui/ConfidenceBar";
import { ErrorState } from "@/components/ui/ErrorState";
import { Input } from "@/components/ui/Input";
import { LoadingState } from "@/components/ui/LoadingState";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { StageIndicator } from "@/components/ui/StageIndicator";
import { DemoBanner } from "@/components/shared/DemoBanner";
import { ICDR_STAGES } from "@/constants/icdr";
import { ApiClientError } from "@/lib/api/client";
import { queryClinicalRag } from "@/lib/api/analysis";
import {
  downloadAdHocReportPdf,
  downloadPersistedAnalysisPdf,
  fetchAnalysisById,
} from "@/lib/api/scans";
import type {
  ClinicalRagQueryResponse,
  PersistedAnalysisDetailResponse,
} from "@/lib/api/types";
import {
  updateDemoReviewStatus,
  useDemoAnalyses,
} from "@/lib/demo-store";
import {
  updateRealAnalysisReviewStatus,
  useRealAnalyses,
  type StoredRealAnalysis,
} from "@/lib/real-analysis-store";
import { runDemoRagSearch } from "@/mock-data/knowledge-base";
import type { ReviewStatus } from "@/types/retinal";

function RealAnalysisResultView({ entry }: { entry: StoredRealAnalysis }) {
  const { response, context } = entry;
  const { prediction, explainability, visual_retrieval, clinical_evidence } =
    response.analysis;

  const [gradCamView, setGradCamView] = useState<
    "side-by-side" | "overlay" | "heatmap" | "original"
  >("side-by-side");
  const [overlayBlendOpacity, setOverlayBlendOpacity] = useState<number>(
    Math.round((explainability.gradcam?.overlay_opacity ?? 0.45) * 100)
  );

  // Follow-up real Clinical RAG query state
  const [followUpQuestion, setFollowUpQuestion] = useState("");
  const [followUpLoading, setFollowUpLoading] = useState(false);
  const [followUpError, setFollowUpError] = useState<string | null>(null);
  const [followUpResponse, setFollowUpResponse] =
    useState<ClinicalRagQueryResponse | null>(null);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [pdfError, setPdfError] = useState<string | null>(null);

  const stage = ICDR_STAGES[prediction.predicted_grade];
  const hitlTriggered =
    prediction.confidence_percentage < 70 || prediction.predicted_grade >= 3;

  const handleDownloadPdf = async () => {
    if (pdfLoading) return;
    setPdfError(null);
    setPdfLoading(true);
    const reportRef =
      response.analysis_ref || response.scan_ref || response.request_id;
    try {
      if (response.persisted_analysis_id) {
        await downloadPersistedAnalysisPdf(
          String(response.persisted_analysis_id),
          `${reportRef}_Clinical_Report.pdf`
        );
      } else {
        await downloadAdHocReportPdf(
          {
            analysis_id: reportRef,
            patient_name: context.patientLabel || "Anonymous Screening",
            patient_id: context.patientId || response.patient_ref || "N/A",
            eye_side: context.eyeSide,
            predicted_grade: prediction.predicted_grade,
            grade_name: stage.name,
            confidence_pct: prediction.confidence_percentage,
            clinical_summary:
              clinical_evidence.answer ||
              "Automated ICDR screening and Grad-CAM++ attribution completed.",
            citations: (clinical_evidence.citations || []).map(
              (c) => c.citation_id || c.document_id
            ),
            original_image_b64: context.imagePreviewUrl,
            gradcam_overlay_b64:
              explainability.gradcam?.overlay_data_url ?? null,
          },
          `${reportRef}_Clinical_Report.pdf`
        );
      }
    } catch (err) {
      setPdfError(
        err instanceof Error ? err.message : "Unable to download PDF report."
      );
    } finally {
      setPdfLoading(false);
    }
  };

  const handleFollowUpSubmit = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();
    const cleaned = followUpQuestion.trim();
    if (cleaned.length < 3 || followUpLoading) {
      setFollowUpError(
        "Please enter at least 3 characters to query Clinical RAG."
      );
      return;
    }

    setFollowUpError(null);
    setFollowUpLoading(true);
    try {
      const res = await queryClinicalRag({
        question: cleaned,
        top_k: 5,
        include_sources: true,
      });
      setFollowUpResponse(res);
    } catch (err) {
      setFollowUpError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to query Clinical RAG right now."
      );
    } finally {
      setFollowUpLoading(false);
    }
  };

  // Prefer fresh follow-up Clinical RAG response if user asked a new question on this page
  const activeClinical = followUpResponse
    ? {
        status: "completed" as const,
        reason: null,
        error: null,
        question: followUpResponse.question,
        answer_status: followUpResponse.answer_status,
        evidence_sufficient: followUpResponse.evidence_sufficient,
        abstention_reason: followUpResponse.abstention_reason,
        answer: followUpResponse.answer,
        citations: followUpResponse.citations,
        retrieval_metadata: followUpResponse.retrieval_metadata,
        limitations: followUpResponse.limitations,
      }
    : clinical_evidence;

  const gradcam = explainability.gradcam;
  const hasRealHeatmap = Boolean(gradcam?.heatmap_data_url);
  const hasRealOverlay = Boolean(gradcam?.overlay_data_url);
  const isPersistedInDb = Boolean(
    response.persisted_analysis_id || response.scan_ref || response.analysis_ref
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/analyze"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#475569] hover:text-[#2563EB]"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Analyze Another Scan
        </Link>
        {isPersistedInDb ? (
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="success">
              Persisted Clinical Record (
              {response.scan_ref || response.analysis_ref || "PostgreSQL"})
            </Badge>
            <Button
              type="button"
              variant="primary"
              size="sm"
              onClick={handleDownloadPdf}
              disabled={pdfLoading}
            >
              {pdfLoading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <FileDown className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {pdfLoading ? "Generating PDF..." : "Download PDF"}
            </Button>
          </div>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="neutral">Transient Browser-Session Record</Badge>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleDownloadPdf}
              disabled={pdfLoading}
            >
              {pdfLoading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <FileDown className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {pdfLoading ? "Generating PDF..." : "Download PDF"}
            </Button>
          </div>
        )}
      </div>

      {pdfError && (
        <div
          role="alert"
          className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-2.5 text-xs text-[#991B1B]"
        >
          {pdfError}
        </div>
      )}

      <PageHeader
        title={`Retinal Analysis — ${response.request_id}`}
        description={`${context.fileName} • ${context.eyeSide} • ${response.image_dimensions.width}×${response.image_dimensions.height} px • ${response.processing_duration_ms.toFixed(0)} ms`}
        badgeText={
          response.status === "partial"
            ? "Partial Backend Results"
            : "Real FastAPI Analysis"
        }
      />

      {response.status === "partial" && (
        <div
          role="alert"
          className="rounded-2xl border border-[#FDE68A] bg-[#FFFBEB] px-4 py-3 flex items-start gap-3 text-xs text-[#92400E]"
        >
          <AlertTriangle
            className="h-4 w-4 shrink-0 mt-0.5"
            aria-hidden="true"
          />
          <div>
            <p className="font-bold">Partial Analysis Completed</p>
            <p className="mt-0.5">
              Core ICDR prediction completed, while one or more optional
              modules reported a failure below.
            </p>
          </div>
        </div>
      )}

      {entry.imagesTruncatedFromStorage && (
        <div className="rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 py-2.5 text-xs text-[#475569]">
          Note: Full-resolution Grad-CAM PNG payloads exceeded browser{" "}
          <code className="font-mono">sessionStorage</code> quota across page
          reload and were omitted from temporary storage.
        </div>
      )}

      {/* 1. Scan & Model Context + Actual ICDR Prediction */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card padding="md" className="lg:col-span-5 space-y-4">
          <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
            <h2 className="text-base font-bold text-[#0F172A]">
              Scan &amp; Validation Metadata
            </h2>
            <Badge tone="success">
              Validation: {response.validation.category}
            </Badge>
          </div>

          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <span className="block text-xs text-[#475569]">File Name</span>
              <span className="font-semibold text-[#0F172A] break-all">
                {context.fileName}
              </span>
            </div>
            <div>
              <span className="block text-xs text-[#475569]">
                Session Reference
              </span>
              <span className="font-mono font-semibold text-[#0F172A]">
                {context.patientId || context.patientLabel || "Unassigned"}
              </span>
            </div>
            <div>
              <span className="block text-xs text-[#475569]">Eye Laterality</span>
              <span className="font-semibold text-[#0F172A]">
                {context.eyeSide}
              </span>
            </div>
            <div>
              <span className="block text-xs text-[#475569]">
                Model Architecture
              </span>
              <span className="font-mono text-xs font-semibold text-[#0F172A]">
                {prediction.model.variant} ({prediction.model.device})
              </span>
            </div>
            <div>
              <span className="block text-xs text-[#475569]">Preprocessing</span>
              <span className="font-mono text-xs text-[#0F172A]">
                {prediction.model.use_ben_graham
                  ? "Ben Graham 224×224"
                  : "Resize 224×224"}
              </span>
            </div>
            <div>
              <span className="block text-xs text-[#475569]">
                Local Review Tag
              </span>
              <Badge
                tone={
                  entry.localReviewStatus === "Confirmed"
                    ? "success"
                    : entry.localReviewStatus === "Amended"
                      ? "primary"
                      : "warning"
                }
              >
                {entry.localReviewStatus}
              </Badge>
            </div>
          </div>

          {context.clinicalNotes && (
            <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3 text-xs text-[#334155]">
              <strong className="text-[#0F172A]">Session Notes: </strong>
              {context.clinicalNotes}
            </div>
          )}
        </Card>

        <Card padding="md" className="lg:col-span-7 space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#E2E8F0] pb-3.5">
            <div>
              <span className="text-xs font-semibold uppercase tracking-wider text-[#475569]">
                Predicted ICDR Stage (AI Decision Support)
              </span>
              <div className="mt-1.5 flex flex-wrap items-center gap-2.5">
                <StageIndicator
                  grade={prediction.predicted_grade}
                  label={`Grade ${prediction.predicted_grade}: ${prediction.predicted_label}`}
                  tone={stage.tone}
                />
                <Badge tone="primary">
                  Confidence: {prediction.confidence_percentage.toFixed(2)}%
                </Badge>
              </div>
              <p className="mt-2 text-xs text-[#475569]">
                AI-generated decision support only — requires verification by a
                qualified ophthalmologist.
              </p>
            </div>

            <Badge tone={stage.vtdr ? "danger" : stage.referableDr ? "warning" : "success"}>
              {stage.triagePriority}
            </Badge>
          </div>

          <div className="space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#475569]">
              5-Stage ICDR Class Probabilities
            </h3>
            {prediction.probabilities.map((probItem) => {
              const st = ICDR_STAGES[probItem.grade];
              return (
                <ConfidenceBar
                  key={probItem.grade}
                  label={`Grade ${probItem.grade}: ${probItem.label}`}
                  value={probItem.percentage}
                  tone={st.tone === "info" ? "primary" : st.tone}
                  highlight={probItem.grade === prediction.predicted_grade}
                />
              );
            })}
          </div>
        </Card>
      </div>

      <CarotidMarkerCard
        imageUrl={context.imagePreviewUrl}
        fileName={context.fileName}
      />

      {/* 2. Warnings + Session-only Clinician Review */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card
          padding="md"
          className={`lg:col-span-7 ${
            hitlTriggered
              ? "border-[#FED7AA] bg-[#FFF7ED]/50"
              : "border-[#A7F3D0] bg-[#ECFDF5]/40"
          }`}
        >
          <div className="flex items-center justify-between gap-2 pb-2.5 mb-2.5 border-b border-[#E2E8F0]">
            <div className="flex items-center gap-2">
              <ShieldAlert
                className={`h-5 w-5 ${
                  hitlTriggered ? "text-[#EA580C]" : "text-[#10B981]"
                }`}
                aria-hidden="true"
              />
              <h2 className="text-base font-bold text-[#0F172A]">
                Clinical Safeguards &amp; Model Notices
              </h2>
            </div>
            <Badge tone={hitlTriggered ? "orange" : "success"}>
              {hitlTriggered
                ? "HITL Review Escalated"
                : "Specialist Verification Required"}
            </Badge>
          </div>
          <ul className="space-y-1.5 text-sm text-[#334155]">
            {prediction.warnings.map((w) => (
              <li key={w} className="flex items-start gap-2">
                <AlertTriangle
                  className="h-4 w-4 text-[#F59E0B] shrink-0 mt-0.5"
                  aria-hidden="true"
                />
                <span>{w}</span>
              </li>
            ))}
            <li className="flex items-start gap-2">
              <CheckCircle2
                className="h-4 w-4 text-[#10B981] shrink-0 mt-0.5"
                aria-hidden="true"
              />
              <span>{response.clinical_disclaimer}</span>
            </li>
          </ul>
        </Card>

        <Card padding="md" className="lg:col-span-5">
          <div className="flex items-center gap-2 pb-2.5 mb-3 border-b border-[#E2E8F0]">
            <UserCheck className="h-5 w-5 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-base font-bold text-[#0F172A]">
              Session Review Tag
            </h2>
          </div>
          <p className="text-xs text-[#475569] mb-3">
            {isPersistedInDb
              ? `Saved to PostgreSQL (${response.scan_ref ?? "Persisted Scan"}). Manage local session review status:`
              : "Stored in browser session memory for transient inspection:"}
          </p>
          <div className="flex flex-wrap gap-2">
            {(["Pending Review", "Confirmed", "Amended"] as const).map(
              (status) => (
                <Button
                  key={status}
                  size="sm"
                  variant={
                    entry.localReviewStatus === status ? "primary" : "outline"
                  }
                  onClick={() => updateRealAnalysisReviewStatus(entry.id, status)}
                >
                  {status}
                </Button>
              )
            )}
          </div>
        </Card>
      </div>

      {/* 3. Real Grad-CAM Explainability Panel */}
      <Card padding="md">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 pb-4 mb-5 border-b border-[#E2E8F0]">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-bold text-[#0F172A]">
                Explainability &amp; Grad-CAM Panel
              </h2>
              <Badge
                tone={
                  explainability.status === "completed" && hasRealHeatmap
                    ? "success"
                    : explainability.status === "failed"
                      ? "danger"
                      : "warning"
                }
              >
                {explainability.status === "completed"
                  ? hasRealHeatmap
                    ? "Model Grad-CAM Output"
                    : "Reloaded (Binary Omitted)"
                  : explainability.status === "skipped"
                    ? "Skipped"
                    : "Grad-CAM Failed"}
              </Badge>
            </div>
            {gradcam && (
              <p className="mt-1 text-xs text-[#475569]">
                Target Layer:{" "}
                <code className="font-mono">{gradcam.target_layer}</code> •
                Explained Class: <strong>{gradcam.target_class_label}</strong>{" "}
                • {gradcam.heatmap_dimensions.width}×
                {gradcam.heatmap_dimensions.height} px
              </p>
            )}
          </div>

          {explainability.status === "completed" && hasRealHeatmap && (
            <div className="inline-flex flex-wrap max-w-full rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-1 self-start">
              {(
                [
                  { id: "side-by-side", label: "Side-by-Side" },
                  { id: "overlay", label: "Overlay" },
                  { id: "heatmap", label: "Heatmap" },
                  { id: "original", label: "Original" },
                ] as const
              ).map((mode) => (
                <button
                  key={mode.id}
                  type="button"
                  onClick={() => setGradCamView(mode.id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                    gradCamView === mode.id
                      ? "bg-white text-[#0F172A] border border-[#E2E8F0] shadow-xs"
                      : "text-[#475569]"
                  }`}
                >
                  {mode.label}
                </button>
              ))}
            </div>
          )}
        </div>

        {explainability.status === "failed" ? (
          <div
            role="alert"
            className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-4 flex items-start gap-3 text-xs text-[#991B1B]"
          >
            <ImageOff className="h-5 w-5 shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <p className="font-bold">Grad-CAM Unavailable</p>
              <p className="mt-1">
                {explainability.error ||
                  "Grad-CAM heatmap generation failed for this scan."}
              </p>
            </div>
          </div>
        ) : explainability.status === "skipped" ? (
          <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-xs text-[#475569]">
            {explainability.reason || "Grad-CAM was skipped for this request."}
          </div>
        ) : !hasRealHeatmap ? (
          <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-xs text-[#475569]">
            Grad-CAM completed on the backend, but binary image data URLs are no
            longer in memory after page refresh. Re-upload the scan on{" "}
            <Link href="/analyze" className="text-[#2563EB] font-semibold underline">
              Analyze
            </Link>{" "}
            to inspect full-resolution overlays.
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-8">
              {gradCamView === "side-by-side" ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="rounded-xl border border-[#E2E8F0] bg-[#0B1120] p-2">
                    {context.imagePreviewUrl ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={context.imagePreviewUrl}
                        alt="Original uploaded retinal scan"
                        className="w-full h-56 object-contain rounded-lg"
                      />
                    ) : (
                      <div className="h-56 flex items-center justify-center text-xs text-[#CBD5E1]">
                        Original preview unavailable after reload
                      </div>
                    )}
                    <p className="mt-1.5 text-center text-xs text-[#CBD5E1]">
                      Original Uploaded Image
                    </p>
                  </div>

                  <div className="rounded-xl border border-[#E2E8F0] bg-[#0B1120] p-2">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={
                        hasRealOverlay
                          ? gradcam!.overlay_data_url
                          : gradcam!.heatmap_data_url
                      }
                      alt="Model-generated Grad-CAM overlay"
                      className="w-full h-56 object-contain rounded-lg"
                    />
                    <p className="mt-1.5 text-center text-xs text-[#CBD5E1]">
                      Backend Grad-CAM Overlay (
                      {Math.round(gradcam!.overlay_opacity * 100)}%)
                    </p>
                  </div>
                </div>
              ) : (
                <div className="rounded-xl border border-[#E2E8F0] bg-[#0B1120] p-3">
                  <div className="relative h-64 w-full overflow-hidden rounded-lg flex items-center justify-center">
                    {gradCamView === "original" && context.imagePreviewUrl && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={context.imagePreviewUrl}
                        alt="Original retinal scan"
                        className="w-full h-full object-contain"
                      />
                    )}
                    {gradCamView === "heatmap" && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={gradcam!.heatmap_data_url}
                        alt="Grad-CAM spatial activation heatmap"
                        className="w-full h-full object-contain"
                      />
                    )}
                    {gradCamView === "overlay" && (
                      <>
                        {context.imagePreviewUrl ? (
                          <div className="relative w-full h-full">
                            {/* eslint-disable-next-line @next/next/no-img-element */}
                            <img
                              src={context.imagePreviewUrl}
                              alt="Original scan base"
                              className="w-full h-full object-contain"
                            />
                            {/* eslint-disable-next-line @next/next/no-img-element */}
                            <img
                              src={gradcam!.heatmap_data_url}
                              alt="Grad-CAM heatmap blend"
                              style={{ opacity: overlayBlendOpacity / 100 }}
                              className="absolute inset-0 w-full h-full object-contain pointer-events-none"
                            />
                          </div>
                        ) : (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img
                            src={gradcam!.overlay_data_url}
                            alt="Grad-CAM overlay"
                            className="w-full h-full object-contain"
                          />
                        )}
                      </>
                    )}
                  </div>
                </div>
              )}
            </div>

            <div className="lg:col-span-4 space-y-4">
              {gradCamView === "overlay" && context.imagePreviewUrl && (
                <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4">
                  <div className="flex items-center justify-between mb-2">
                    <label
                      htmlFor="real-gradcam-opacity"
                      className="inline-flex items-center gap-2 text-xs font-bold text-[#0F172A]"
                    >
                      <SlidersHorizontal
                        className="h-4 w-4 text-[#2563EB]"
                        aria-hidden="true"
                      />
                      Overlay Display Blend
                    </label>
                    <span className="font-mono text-xs font-bold text-[#2563EB]">
                      {overlayBlendOpacity}%
                    </span>
                  </div>
                  <input
                    id="real-gradcam-opacity"
                    type="range"
                    min={0}
                    max={100}
                    value={overlayBlendOpacity}
                    onChange={(e) =>
                      setOverlayBlendOpacity(Number(e.target.value))
                    }
                    className="w-full accent-[#2563EB] cursor-pointer"
                  />
                </div>
              )}

              <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3.5 text-xs text-[#334155] space-y-1.5">
                <p className="font-bold text-[#0F172A]">Legend &amp; Attribution</p>
                <p>
                  Warm red/yellow regions indicate spatial areas with higher
                  gradient contribution to{" "}
                  <strong>{gradcam!.target_class_label}</strong>.
                </p>
                <p className="text-[#475569]">
                  Activation tensor:{" "}
                  <code className="font-mono">
                    [{gradcam!.activation_shape.join(", ")}]
                  </code>
                </p>
              </div>
            </div>
          </div>
        )}
      </Card>

      {/* 4. Real Clinical RAG Evidence & Visual RAG Similar Cases */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Clinical Evidence */}
        <Card padding="md" className="lg:col-span-7 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#E2E8F0]">
            <div className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
              <h2 className="text-base font-bold text-[#0F172A]">
                Clinical RAG Evidence
              </h2>
            </div>
            <Badge
              tone={
                activeClinical.status === "failed"
                  ? "danger"
                  : activeClinical.status === "skipped"
                    ? "neutral"
                    : activeClinical.answer_status === "insufficient_evidence"
                      ? "warning"
                      : "success"
              }
            >
              {activeClinical.status === "skipped"
                ? "Skipped"
                : activeClinical.status === "failed"
                  ? "Unavailable"
                  : activeClinical.answer_status === "insufficient_evidence"
                    ? "Abstained (Insufficient Evidence)"
                    : activeClinical.answer_status || "Completed"}
            </Badge>
          </div>

          {activeClinical.status === "skipped" && (
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-xs text-[#475569]">
              <strong className="text-[#0F172A]">Skipped: </strong>
              {activeClinical.reason ||
                "No clinical question was supplied during scan submission."}{" "}
              Use the form below to query the clinical guideline corpus directly.
            </div>
          )}

          {activeClinical.status === "failed" && (
            <div
              role="alert"
              className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-4 text-xs text-[#991B1B]"
            >
              <strong>Clinical RAG Unavailable: </strong>
              {activeClinical.error}
            </div>
          )}

          {activeClinical.status === "completed" && (
            <>
              {activeClinical.question && (
                <p className="text-xs text-[#475569]">
                  <strong>Query:</strong> {activeClinical.question}
                </p>
              )}

              {activeClinical.evidence_sufficient === false &&
                activeClinical.abstention_reason && (
                  <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3.5 text-xs text-[#92400E]">
                    <strong>Abstention Notice: </strong>
                    {activeClinical.abstention_reason}
                  </div>
                )}

              {activeClinical.answer && (
                <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4 text-sm text-[#334155] leading-relaxed whitespace-pre-line">
                  {activeClinical.answer}
                </div>
              )}

              {activeClinical.citations.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[#475569]">
                    Verified Guideline Citations ({activeClinical.citations.length})
                  </h3>
                  {activeClinical.citations.map((cit) => (
                    <div
                      key={cit.citation_id}
                      className="rounded-xl border border-[#E2E8F0] bg-white p-3.5 space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono text-xs font-bold text-[#2563EB]">
                          [{cit.chunk_id}]
                        </span>
                        <div className="flex flex-wrap gap-1.5">
                          {cit.page_number !== null && (
                            <Badge tone="neutral">Page {cit.page_number}</Badge>
                          )}
                          {cit.publication_year !== null && (
                            <Badge tone="neutral">{cit.publication_year}</Badge>
                          )}
                        </div>
                      </div>
                      <p className="text-xs font-bold text-[#0F172A]">
                        {cit.document_title}
                      </p>
                      <p className="text-xs text-[#475569]">
                        {cit.organization ? `${cit.organization} • ` : ""}
                        Section: {cit.section}
                      </p>
                      <p className="text-xs text-[#334155] leading-relaxed">
                        {cit.supporting_excerpt}
                      </p>
                      {cit.source_url && (
                        <a
                          href={cit.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-xs font-semibold text-[#2563EB] hover:underline"
                        >
                          Source Reference
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </a>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {activeClinical.retrieval_metadata && (
                <p className="text-[11px] text-[#475569]">
                  Model: {activeClinical.retrieval_metadata.embedding_model} •{" "}
                  {activeClinical.retrieval_metadata.vector_backend} •{" "}
                  {activeClinical.retrieval_metadata.total_indexed_documents}{" "}
                  documents /{" "}
                  {activeClinical.retrieval_metadata.total_indexed_chunks} chunks
                </p>
              )}
            </>
          )}

          {/* Direct Follow-up Question Form -> POST /api/v1/clinical-rag/query */}
          <form
            onSubmit={handleFollowUpSubmit}
            className="pt-3 border-t border-[#E2E8F0] space-y-2"
          >
            <label
              htmlFor="followUpRag"
              className="block text-xs font-semibold text-[#334155]"
            >
              Ask a Clinical Guideline Question
            </label>
            <div className="flex flex-col sm:flex-row gap-2">
              <Input
                id="followUpRag"
                value={followUpQuestion}
                onChange={(e) => setFollowUpQuestion(e.target.value)}
                placeholder="e.g. What are anti-VEGF recommendations for DME?"
              />
              <Button
                type="submit"
                variant="primary"
                size="md"
                className="shrink-0"
                disabled={followUpLoading}
              >
                {followUpLoading ? (
                  <Loader2
                    className="h-4 w-4 animate-spin"
                    aria-hidden="true"
                  />
                ) : (
                  <Send className="h-4 w-4" aria-hidden="true" />
                )}
                Ask
              </Button>
            </div>
            {followUpError && (
              <p role="alert" className="text-xs font-semibold text-[#B91C1C]">
                {followUpError}
              </p>
            )}
          </form>
        </Card>

        {/* Visual RAG Similar Cases */}
        <Card padding="md" className="lg:col-span-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#E2E8F0]">
            <h2 className="text-base font-bold text-[#0F172A]">
              Visual RAG Reference Cases
            </h2>
            <Badge
              tone={
                visual_retrieval.status === "completed"
                  ? "primary"
                  : visual_retrieval.status === "failed"
                    ? "danger"
                    : "neutral"
              }
            >
              {visual_retrieval.status === "completed"
                ? `${visual_retrieval.returned_count} Matches`
                : visual_retrieval.status}
            </Badge>
          </div>

          {visual_retrieval.status === "failed" ? (
            <div
              role="alert"
              className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-4 text-xs text-[#991B1B]"
            >
              <strong>Visual Retrieval Unavailable: </strong>
              {visual_retrieval.error ||
                "Reference retinal similarity index unavailable."}
            </div>
          ) : visual_retrieval.status === "skipped" ? (
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-xs text-[#475569]">
              {visual_retrieval.reason || "Visual retrieval was skipped."}
            </div>
          ) : (
            <>
              <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs text-[#475569] space-y-1">
                <p>
                  <strong className="text-[#0F172A]">Reference Only:</strong>{" "}
                  Visually similar retinal cases are not confirmed diagnoses.
                </p>
                {visual_retrieval.total_reference_cases_searched !== null && (
                  <p>
                    Searched{" "}
                    <strong>
                      {visual_retrieval.total_reference_cases_searched}
                    </strong>{" "}
                    indexed reference cases ({visual_retrieval.embedding_dimension}
                    -D cosine similarity).
                  </p>
                )}
              </div>

              {visual_retrieval.similar_cases.length === 0 ? (
                <div className="rounded-xl border border-[#E2E8F0] bg-white p-4 text-xs text-[#475569]">
                  No reference cases matched the requested criteria.
                </div>
              ) : (
                <div className="space-y-3">
                  {visual_retrieval.similar_cases.map((sc) => (
                    <div
                      key={sc.case_id}
                      className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono text-xs font-bold text-[#0F172A]">
                          #{sc.retrieval_rank} • {sc.case_id}
                        </span>
                        <Badge tone="primary">
                          Cosine {(sc.similarity_score * 100).toFixed(1)}%
                        </Badge>
                      </div>
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        {sc.icdr_grade !== null && sc.icdr_label ? (
                          <StageIndicator
                            grade={sc.icdr_grade}
                            label={`G${sc.icdr_grade}: ${sc.icdr_label}`}
                            tone={ICDR_STAGES[sc.icdr_grade].tone}
                          />
                        ) : (
                          <Badge tone="neutral">Grade Unlabeled</Badge>
                        )}
                      </div>
                      <div className="flex items-center gap-2 text-xs text-[#475569]">
                        <FileText
                          className="h-3.5 w-3.5 text-[#2563EB] shrink-0"
                          aria-hidden="true"
                        />
                        <span>{sc.dataset_name}</span>
                      </div>
                      {sc.image_reference && (
                        <p className="font-mono text-[11px] text-[#475569] break-all">
                          Ref: {sc.image_reference}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </Card>
      </div>
    </div>
  );
}

function AnalysisResultContent() {
  const params = useParams<{ id: string }>();
  const analysisId = params?.id ?? "";

  const realAnalyses = useRealAnalyses();
  const realMatch = realAnalyses.find((item) => item.id === analysisId);

  const demoAnalyses = useDemoAnalyses();
  const demoMatch = demoAnalyses.find((item) => item.id === analysisId) ?? null;

  const [persistedDetail, setPersistedDetail] =
    useState<PersistedAnalysisDetailResponse | null>(null);
  const [persistedLoading, setPersistedLoading] = useState(
    Boolean(!realMatch && !demoMatch && analysisId)
  );
  const [persistedError, setPersistedError] = useState<string | null>(null);

  useEffect(() => {
    if (realMatch || demoMatch || !analysisId) return;
    const controller = new AbortController();
    fetchAnalysisById(analysisId, controller.signal)
      .then((res) => {
        setPersistedDetail(res);
        setPersistedError(null);
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setPersistedError(
          err instanceof Error
            ? err.message
            : "Unable to load persisted analysis record."
        );
      })
      .finally(() => setPersistedLoading(false));
    return () => controller.abort();
  }, [realMatch, demoMatch, analysisId]);

  // Grad-CAM demonstration controls (only used for seeded legacy demo records)
  const [gradCamView, setGradCamView] = useState<
    "overlay" | "side-by-side" | "original"
  >("side-by-side");
  const [opacity, setOpacity] = useState<number>(60);
  const [ragQuestion, setRagQuestion] = useState("");
  const [ragDemoReply, setRagDemoReply] = useState<string | null>(null);
  const [pdfModalOpen, setPdfModalOpen] = useState(false);

  if (realMatch) {
    return <RealAnalysisResultView entry={realMatch} />;
  }

  if (persistedLoading) {
    return (
      <LoadingState
        title="Loading persisted analysis record..."
        description="Fetching authorized scan, Grad-CAM artifacts, and clinical RAG evidence."
      />
    );
  }

  if (persistedDetail) {
    return <PersistedAnalysisView detail={persistedDetail} />;
  }

  if (!demoMatch) {
    return (
      <ErrorState
        title="Analysis Record Not Found"
        description={
          persistedError ||
          `No persisted or session analysis matched ID "${analysisId}". Run a new analysis or check History.`
        }
        action={
          <div className="flex gap-3">
            <Link
              href="/history"
              className="inline-flex h-10 items-center rounded-xl border border-[#E2E8F0] bg-white px-4 text-sm font-semibold text-[#0F172A]"
            >
              View History
            </Link>
            <Link
              href="/analyze"
              className="inline-flex h-10 items-center rounded-xl bg-[#2563EB] px-4 text-sm font-semibold text-white"
            >
              New Analysis
            </Link>
          </div>
        }
      />
    );
  }

  const record = demoMatch;
  const stage = ICDR_STAGES[record.predictedGrade];
  const hitlTriggered = record.confidence < 70 || record.predictedGrade >= 3;

  const handleReviewChange = (status: ReviewStatus) => {
    updateDemoReviewStatus(record.id, status);
  };

  const handleAskRag = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!ragQuestion.trim()) return;
    const res = runDemoRagSearch(ragQuestion);
    setRagDemoReply(res.summary);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-3">
        <Link
          href="/history"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#475569] hover:text-[#2563EB]"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to History
        </Link>
      </div>

      <PageHeader
        title={`Seeded Demo Record — ${record.id}`}
        description={`${record.patientName} (${record.patientId}) • ${record.eyeSide} • ${record.analyzedAt}`}
        badgeText="Demonstration Data"
        actions={
          <Button
            variant="outline"
            size="md"
            onClick={() => setPdfModalOpen(true)}
          >
            <FileText className="h-4 w-4" aria-hidden="true" />
            PDF Preview (Demo)
          </Button>
        }
      />

      <DemoBanner message="This is a seeded UI demonstration record (NOT a real backend prediction). Upload a scan on Analyze to view real FastAPI results." />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card padding="md" className="lg:col-span-5 space-y-4">
          <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
            <h2 className="text-base font-bold text-[#0F172A]">
              Demo Scan Metadata
            </h2>
            <Badge tone="warning">Seeded Sample</Badge>
          </div>

          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <span className="block text-xs text-[#475569]">Patient Name</span>
              <span className="font-semibold text-[#0F172A]">
                {record.patientName}
              </span>
            </div>
            <div>
              <span className="block text-xs text-[#475569]">Patient ID</span>
              <span className="font-mono font-semibold text-[#0F172A]">
                {record.patientId}
              </span>
            </div>
            <div>
              <span className="block text-xs text-[#475569]">Eye Laterality</span>
              <span className="font-semibold text-[#0F172A]">
                {record.eyeSide}
              </span>
            </div>
            <div>
              <span className="block text-xs text-[#475569]">Doctor Review</span>
              <Badge tone="warning">{record.reviewStatus}</Badge>
            </div>
          </div>

          <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3 text-xs text-[#475569]">
            <strong className="text-[#0F172A]">Sample Notes: </strong>
            {record.clinicalNotes}
          </div>
        </Card>

        <Card padding="md" className="lg:col-span-7 space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#E2E8F0] pb-3.5">
            <div>
              <span className="text-xs font-semibold uppercase tracking-wider text-[#475569]">
                Mock ICDR Stage Output
              </span>
              <div className="mt-1.5 flex flex-wrap items-center gap-2.5">
                <StageIndicator
                  grade={stage.grade}
                  label={stage.name}
                  tone={stage.tone}
                />
                <Badge tone="warning">
                  Demo Confidence: {record.confidence.toFixed(1)}%
                </Badge>
              </div>
            </div>

            <Badge tone={stage.vtdr ? "danger" : stage.referableDr ? "warning" : "success"}>
              {stage.triagePriority}
            </Badge>
          </div>

          <div className="space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#475569]">
              5-Stage ICDR Probability Distribution (Mock)
            </h3>
            {ICDR_STAGES.map((s, idx) => (
              <ConfidenceBar
                key={s.grade}
                label={`Grade ${s.grade}: ${s.name}`}
                value={record.probabilities[idx] ?? 0}
                tone={s.tone === "info" ? "primary" : s.tone}
                highlight={s.grade === record.predictedGrade}
              />
            ))}
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card padding="md" className="lg:col-span-7">
          <div className="flex items-center justify-between gap-2 pb-2.5 mb-2.5 border-b border-[#E2E8F0]">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-5 w-5 text-[#EA580C]" aria-hidden="true" />
              <h2 className="text-base font-bold text-[#0F172A]">
                Demo Safeguard Notices
              </h2>
            </div>
            <Badge tone={hitlTriggered ? "orange" : "success"}>
              {hitlTriggered ? "HITL Escalated (Demo)" : "Demo Verified"}
            </Badge>
          </div>
          <p className="text-sm text-[#334155]">{stage.safeguardNote}</p>
        </Card>

        <Card padding="md" className="lg:col-span-5">
          <div className="flex items-center gap-2 pb-2.5 mb-3 border-b border-[#E2E8F0]">
            <UserCheck className="h-5 w-5 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-base font-bold text-[#0F172A]">
              Demo Review Toggle
            </h2>
          </div>
          <div className="flex flex-wrap gap-2">
            {(["Pending Review", "Confirmed", "Amended"] as const).map(
              (status) => (
                <Button
                  key={status}
                  size="sm"
                  variant={record.reviewStatus === status ? "primary" : "outline"}
                  onClick={() => handleReviewChange(status)}
                >
                  {status}
                </Button>
              )
            )}
          </div>
        </Card>
      </div>

      <Card padding="md">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 pb-4 mb-5 border-b border-[#E2E8F0]">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-bold text-[#0F172A]">
                Grad-CAM Placeholder (Demo Record)
              </h2>
              <Badge tone="warning">Placeholder Visual Only</Badge>
            </div>
          </div>

          <div className="inline-flex rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-1 self-start">
            {(
              [
                { id: "side-by-side", label: "Side-by-Side" },
                { id: "overlay", label: "Overlay" },
                { id: "original", label: "Original" },
              ] as const
            ).map((mode) => (
              <button
                key={mode.id}
                type="button"
                onClick={() => setGradCamView(mode.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                  gradCamView === mode.id
                    ? "bg-white text-[#0F172A] border border-[#E2E8F0]"
                    : "text-[#475569]"
                }`}
              >
                {mode.label}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
          <div className="lg:col-span-8">
            <div className="rounded-xl border border-[#E2E8F0] bg-[#0B1120] p-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={record.imageUrl}
                alt="Demo retinal illustration"
                className="w-full h-56 object-contain"
              />
            </div>
          </div>
          <div className="lg:col-span-4 space-y-4">
            <label
              htmlFor="result-gradcam-opacity"
              className="inline-flex items-center gap-2 text-xs font-bold text-[#0F172A]"
            >
              <SlidersHorizontal className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
              Overlay Opacity ({opacity}%)
            </label>
            <input
              id="result-gradcam-opacity"
              type="range"
              min={0}
              max={100}
              value={opacity}
              onChange={(e) => setOpacity(Number(e.target.value))}
              className="w-full accent-[#2563EB] cursor-pointer"
            />
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card padding="md" className="lg:col-span-7 space-y-4">
          <h2 className="text-base font-bold text-[#0F172A]">
            Demo RAG Citations
          </h2>
          <p className="text-sm text-[#334155]">{record.ragAnswer}</p>
          <form onSubmit={handleAskRag} className="flex gap-2">
            <Input
              value={ragQuestion}
              onChange={(e) => setRagQuestion(e.target.value)}
              placeholder="Ask demo keyword search..."
            />
            <Button type="submit" variant="primary" size="md">
              Ask
            </Button>
          </form>
          {ragDemoReply && (
            <p className="text-xs text-[#1E3A8A]">{ragDemoReply}</p>
          )}
        </Card>

        <Card padding="md" className="lg:col-span-5 space-y-3">
          <h2 className="text-base font-bold text-[#0F172A]">
            Demo Similar Cases
          </h2>
          {record.similarCases.map((sc) => (
            <div
              key={sc.id}
              className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs"
            >
              <span className="font-mono font-bold text-[#0F172A]">{sc.id}</span>{" "}
              — {sc.lesionSummary}
            </div>
          ))}
        </Card>
      </div>

      <Modal
        open={pdfModalOpen}
        onClose={() => setPdfModalOpen(false)}
        title="Clinical Triage Report Preview (Demonstration)"
        subtitle="PDF export requires backend ReportLab phase."
      >
        <div className="space-y-4 text-xs text-[#334155]">
          <p>Demonstration layout preview for {record.id}.</p>
          <div className="flex justify-end">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setPdfModalOpen(false)}
            >
              Close
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

export default function AnalysisResultPage() {
  return (
    <Suspense fallback={<LoadingState title="Loading analysis details..." />}>
      <AnalysisResultContent />
    </Suspense>
  );
}
