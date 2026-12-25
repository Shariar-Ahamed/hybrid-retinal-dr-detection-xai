"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  BookOpen,
  Clock,
  ExternalLink,
  FileDown,
  FileText,
  ImageOff,
  Loader2,
  Send,
  ShieldAlert,
  SlidersHorizontal,
} from "lucide-react";
import { CarotidMarkerCard } from "@/components/analysis/CarotidMarkerCard";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ConfidenceBar } from "@/components/ui/ConfidenceBar";
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { StageIndicator } from "@/components/ui/StageIndicator";
import { ICDR_STAGES } from "@/constants/icdr";
import { queryClinicalRag } from "@/lib/api/analysis";
import { ApiClientError } from "@/lib/api/client";
import {
  buildAuthorizedBinaryUrl,
  downloadPersistedAnalysisPdf,
} from "@/lib/api/scans";
import type {
  ClinicalRagQueryResponse,
  PersistedAnalysisDetailResponse,
  VerifiedCitationItem,
} from "@/lib/api/types";

export function PersistedAnalysisView({
  detail,
}: {
  detail: PersistedAnalysisDetailResponse;
}) {
  const [gradCamView, setGradCamView] = useState<
    "side-by-side" | "overlay" | "heatmap" | "original"
  >("side-by-side");
  const [overlayBlendOpacity, setOverlayBlendOpacity] = useState<number>(45);

  const [followUpQuestion, setFollowUpQuestion] = useState("");
  const [followUpLoading, setFollowUpLoading] = useState(false);
  const [followUpError, setFollowUpError] = useState<string | null>(null);
  const [followUpResponse, setFollowUpResponse] =
    useState<ClinicalRagQueryResponse | null>(null);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [pdfError, setPdfError] = useState<string | null>(null);

  const handleDownloadPdf = async () => {
    if (pdfLoading) return;
    setPdfError(null);
    setPdfLoading(true);
    try {
      await downloadPersistedAnalysisPdf(
        String(detail.analysis_id),
        `${detail.analysis_ref}_Clinical_Report.pdf`
      );
    } catch (err) {
      setPdfError(
        err instanceof Error ? err.message : "Unable to download PDF report."
      );
    } finally {
      setPdfLoading(false);
    }
  };

  const heatmapArtifact = detail.artifacts.find(
    (a) => a.artifact_type === "gradcam_heatmap"
  );
  const overlayArtifact = detail.artifacts.find(
    (a) => a.artifact_type === "gradcam_overlay"
  );
  const visualRagArtifact = detail.artifacts.find(
    (a) => a.artifact_type === "visual_rag_metadata"
  );
  const clinicalRagArtifact = detail.artifacts.find(
    (a) => a.artifact_type === "clinical_rag_metadata"
  );

  const scanImageSrc = buildAuthorizedBinaryUrl(detail.scan.image_url);
  const heatmapSrc = heatmapArtifact?.content_url
    ? buildAuthorizedBinaryUrl(heatmapArtifact.content_url)
    : null;
  const overlaySrc = overlayArtifact?.content_url
    ? buildAuthorizedBinaryUrl(overlayArtifact.content_url)
    : null;

  const grade = detail.predicted_grade;
  const stage = grade !== null ? ICDR_STAGES[grade] : null;
  const hitlTriggered =
    (detail.confidence_percentage ?? 100) < 70 || (grade !== null && grade >= 3);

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

  const persistedCragMeta = clinicalRagArtifact?.metadata ?? {};
  const clinicalCitations: VerifiedCitationItem[] = followUpResponse
    ? followUpResponse.citations
    : Array.isArray(persistedCragMeta.citations)
      ? (persistedCragMeta.citations as VerifiedCitationItem[])
      : [];
  const clinicalAnswer = followUpResponse
    ? followUpResponse.answer
    : typeof persistedCragMeta.answer === "string"
      ? persistedCragMeta.answer
      : null;
  const clinicalQuestionText = followUpResponse
    ? followUpResponse.question
    : typeof persistedCragMeta.question === "string"
      ? persistedCragMeta.question
      : null;
  const clinicalAnswerStatus = followUpResponse
    ? followUpResponse.answer_status
    : typeof persistedCragMeta.answer_status === "string"
      ? persistedCragMeta.answer_status
      : null;
  const clinicalEvidenceSufficient = followUpResponse
    ? followUpResponse.evidence_sufficient
    : typeof persistedCragMeta.evidence_sufficient === "boolean"
      ? persistedCragMeta.evidence_sufficient
      : null;
  const clinicalAbstention = followUpResponse
    ? followUpResponse.abstention_reason
    : typeof persistedCragMeta.abstention_reason === "string"
      ? persistedCragMeta.abstention_reason
      : null;

  const visualMeta = visualRagArtifact?.metadata ?? {};
  const similarCases = Array.isArray(visualMeta.similar_cases)
    ? (visualMeta.similar_cases as Array<Record<string, unknown>>)
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/history"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#475569] hover:text-[#2563EB]"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to Screening History
        </Link>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="primary">{detail.scan.scan_ref}</Badge>
          <Badge tone="success">{detail.analysis_ref}</Badge>
          <Button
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
            Download Clinical PDF
          </Button>
        </div>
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
        title={`Persisted Screening — ${detail.analysis_ref}`}
        description={`${detail.scan.patient_display_name} (${detail.scan.patient_ref}) • ${detail.scan.original_filename} • ${detail.scan.image_width ?? "?"}×${detail.scan.image_height ?? "?"} px`}
        badgeText={
          detail.analysis_status === "partial"
            ? "Partial Screening Record"
            : "Persisted Screening"
        }
      />

      <div
        role="note"
        className="rounded-2xl border border-[#BFDBFE] bg-[#EFF6FF] px-4 py-3 text-xs text-[#1E3A8A]"
      >
        <strong>AI-Assisted Screening Only:</strong>{" "}
        {detail.clinical_disclaimer}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card padding="md" className="lg:col-span-5 space-y-4">
          <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
            <h2 className="text-base font-bold text-[#0F172A]">
              Scan &amp; Consent Metadata
            </h2>
            <Badge tone={detail.validation.is_valid ? "success" : "danger"}>
              Validation: {String(detail.validation.category ?? "unknown")}
            </Badge>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <span className="block text-[#64748B]">Scan Ref</span>
              <span className="font-mono font-bold text-[#0F172A]">
                {detail.scan.scan_ref}
              </span>
            </div>
            <div>
              <span className="block text-[#64748B]">Patient Ref</span>
              <span className="font-mono font-bold text-[#0F172A]">
                {detail.scan.patient_ref}
              </span>
            </div>
            <div>
              <span className="block text-[#64748B]">Model Version</span>
              <span className="font-mono text-[#0F172A] break-all">
                {detail.model_version}
              </span>
            </div>
            <div>
              <span className="block text-[#64748B]">Timestamp</span>
              <span className="font-mono text-[#0F172A]">
                {detail.created_at.slice(0, 19).replace("T", " ")}
              </span>
            </div>
            <div>
              <span className="block text-[#64748B]">AI Screening Consent</span>
              <span className="font-mono font-semibold text-[#0F172A]">
                {detail.scan.ai_screening_consent_version || "N/A"}
              </span>
            </div>
            <div>
              <span className="block text-[#64748B]">Storage Consent</span>
              <span className="font-mono font-semibold text-[#0F172A]">
                {detail.scan.clinical_storage_consent_version || "N/A"}
              </span>
            </div>
          </div>
        </Card>

        <Card padding="md" className="lg:col-span-7 space-y-4">
          {stage && detail.confidence_percentage !== null ? (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#E2E8F0] pb-3.5">
                <div>
                  <span className="text-xs font-semibold uppercase tracking-wider text-[#475569]">
                    Persisted 5-Stage ICDR Output
                  </span>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2.5">
                    <StageIndicator
                      grade={stage.grade}
                      label={detail.predicted_label || stage.name}
                      tone={stage.tone}
                    />
                    <span className="font-mono text-lg font-extrabold text-[#0F172A]">
                      {detail.confidence_percentage.toFixed(1)}%
                    </span>
                  </div>
                </div>
                <Badge
                  tone={
                    stage.vtdr ? "danger" : stage.referableDr ? "warning" : "success"
                  }
                >
                  {stage.triagePriority}
                </Badge>
              </div>

              {hitlTriggered && (
                <div
                  role="alert"
                  className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] px-3.5 py-2.5 text-xs text-[#92400E] flex items-start gap-2"
                >
                  <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
                  <span>
                    Ophthalmologist specialist review is strongly recommended for
                    vision-threatening grades or low-confidence screenings.
                  </span>
                </div>
              )}

              <div className="space-y-2.5">
                {detail.probabilities.map((p) => {
                  const barTone =
                    p.grade === 0
                      ? "success"
                      : p.grade === 1
                        ? "primary"
                        : p.grade === 2
                          ? "warning"
                          : p.grade === 3
                            ? "orange"
                            : "danger";
                  return (
                    <ConfidenceBar
                      key={p.grade}
                      label={`Grade ${p.grade}: ${p.label}`}
                      value={p.percentage}
                      highlight={p.grade === stage.grade}
                      tone={barTone}
                    />
                  );
                })}
              </div>
            </>
          ) : (
            <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-4 text-xs text-[#92400E]">
              <strong>Clinical Prediction Restricted or Unavailable:</strong>{" "}
              {detail.error_message ||
                "Your current operational role may inspect scan processing status only."}
            </div>
          )}
        </Card>
      </div>

      {stage && detail.confidence_percentage !== null && detail.scan.image_url && (
        <CarotidMarkerCard
          imageUrl={scanImageSrc}
          fileName={detail.scan.original_filename || "retinal-scan.png"}
        />
      )}

      {/* Persisted Private Grad-CAM Panel */}
      <Card padding="md">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 pb-4 mb-5 border-b border-[#E2E8F0]">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-bold text-[#0F172A]">
                Persisted Grad-CAM Explainability
              </h2>
              <Badge
                tone={
                  detail.explainability_status === "completed" && heatmapSrc
                    ? "success"
                    : detail.explainability_status === "failed"
                      ? "danger"
                      : "neutral"
                }
              >
                {detail.explainability_status}
              </Badge>
            </div>
            {heatmapArtifact?.metadata && (
              <p className="mt-1 text-xs text-[#475569]">
                Target Layer:{" "}
                <code className="font-mono">
                  {String(heatmapArtifact.metadata.target_layer ?? "unknown")}
                </code>
              </p>
            )}
          </div>

          {heatmapSrc && overlaySrc && (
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

        {!heatmapSrc ? (
          <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 flex items-start gap-3 text-xs text-[#475569]">
            <ImageOff className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
            <span>
              Grad-CAM image artifact is unavailable or restricted for this view.
            </span>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-8">
              {gradCamView === "side-by-side" ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="rounded-xl border border-[#E2E8F0] bg-[#0B1120] p-2">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={scanImageSrc}
                      alt="Authorized original uploaded retinal scan"
                      className="w-full h-56 object-contain rounded-lg"
                    />
                    <p className="mt-1.5 text-center text-xs text-[#CBD5E1]">
                      Private Original Fundus Scan
                    </p>
                  </div>
                  <div className="rounded-xl border border-[#E2E8F0] bg-[#0B1120] p-2">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={overlaySrc || heatmapSrc}
                      alt="Persisted model Grad-CAM overlay"
                      className="w-full h-56 object-contain rounded-lg"
                    />
                    <p className="mt-1.5 text-center text-xs text-[#CBD5E1]">
                      Persisted Grad-CAM Overlay
                    </p>
                  </div>
                </div>
              ) : (
                <div className="rounded-xl border border-[#E2E8F0] bg-[#0B1120] p-3">
                  <div className="relative h-64 w-full overflow-hidden rounded-lg flex items-center justify-center">
                    {gradCamView === "original" && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={scanImageSrc}
                        alt="Original scan"
                        className="w-full h-full object-contain"
                      />
                    )}
                    {gradCamView === "heatmap" && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={heatmapSrc}
                        alt="Grad-CAM heatmap"
                        className="w-full h-full object-contain"
                      />
                    )}
                    {gradCamView === "overlay" && (
                      <div className="relative w-full h-full">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img
                          src={scanImageSrc}
                          alt="Original scan base"
                          className="w-full h-full object-contain"
                        />
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img
                          src={heatmapSrc}
                          alt="Grad-CAM blend"
                          style={{ opacity: overlayBlendOpacity / 100 }}
                          className="absolute inset-0 w-full h-full object-contain pointer-events-none"
                        />
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            <div className="lg:col-span-4 space-y-3">
              {gradCamView === "overlay" && (
                <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4">
                  <div className="flex items-center justify-between mb-2">
                    <label
                      htmlFor="persisted-gradcam-opacity"
                      className="inline-flex items-center gap-2 text-xs font-bold text-[#0F172A]"
                    >
                      <SlidersHorizontal className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
                      Overlay Display Blend
                    </label>
                    <span className="font-mono text-xs font-bold text-[#2563EB]">
                      {overlayBlendOpacity}%
                    </span>
                  </div>
                  <input
                    id="persisted-gradcam-opacity"
                    type="range"
                    min={0}
                    max={100}
                    value={overlayBlendOpacity}
                    onChange={(e) => setOverlayBlendOpacity(Number(e.target.value))}
                    className="w-full accent-[#2563EB] cursor-pointer"
                  />
                </div>
              )}
              <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3.5 text-xs text-[#334155]">
                Files are served exclusively via authorized API routes with{" "}
                <code className="font-mono">Cache-Control: private, no-store</code>.
              </div>
            </div>
          </div>
        )}
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Clinical RAG Citations */}
        <Card padding="md" className="lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
            <div className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
              <h2 className="text-base font-bold text-[#0F172A]">
                Clinical RAG Evidence
              </h2>
            </div>
            <Badge
              tone={
                followUpResponse || detail.clinical_rag_status === "completed"
                  ? "success"
                  : "neutral"
              }
            >
              {followUpResponse
                ? followUpResponse.answer_status
                : detail.clinical_rag_status}
            </Badge>
          </div>

          {clinicalQuestionText && (
            <p className="text-xs text-[#475569]">
              <strong>Query:</strong> {clinicalQuestionText}
            </p>
          )}
          {clinicalEvidenceSufficient === false && clinicalAbstention && (
            <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs text-[#92400E]">
              <strong>Abstention Notice:</strong> {clinicalAbstention}
            </div>
          )}
          {clinicalAnswer && (
            <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3.5 text-sm text-[#334155] whitespace-pre-line">
              {clinicalAnswer}
            </div>
          )}
          {clinicalCitations.length > 0 && (
            <div className="space-y-2.5">
              <h3 className="text-xs font-bold uppercase tracking-wider text-[#475569]">
                Verified Citations ({clinicalCitations.length})
              </h3>
              {clinicalCitations.map((cit) => (
                <div
                  key={cit.citation_id}
                  className="rounded-xl border border-[#E2E8F0] bg-white p-3 text-xs space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-bold text-[#2563EB]">
                      [{cit.chunk_id}]
                    </span>
                    {cit.page_number !== null && (
                      <Badge tone="neutral">Page {cit.page_number}</Badge>
                    )}
                  </div>
                  <p className="font-bold text-[#0F172A]">{cit.document_title}</p>
                  <p className="text-[#334155]">{cit.supporting_excerpt}</p>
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
          {!clinicalAnswer && clinicalAnswerStatus === null && (
            <p className="text-xs text-[#64748B]">
              No Clinical RAG question was supplied at screening submission.
            </p>
          )}

          <form
            onSubmit={handleFollowUpSubmit}
            className="pt-3 border-t border-[#E2E8F0] space-y-2"
          >
            <label
              htmlFor="persistedFollowUpRag"
              className="block text-xs font-semibold text-[#334155]"
            >
              Ask a Clinical Guideline Question
            </label>
            <div className="flex flex-col sm:flex-row gap-2">
              <Input
                id="persistedFollowUpRag"
                value={followUpQuestion}
                onChange={(e) => setFollowUpQuestion(e.target.value)}
                placeholder="e.g. When is urgent referral recommended?"
              />
              <Button type="submit" variant="primary" size="md" className="shrink-0" disabled={followUpLoading}>
                {followUpLoading ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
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

        {/* Visual RAG + Processing Events Timeline */}
        <div className="lg:col-span-5 space-y-6">
          <Card padding="md" className="space-y-3">
            <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
              <h2 className="text-base font-bold text-[#0F172A]">
                Visual RAG Reference Cases
              </h2>
              <Badge tone="primary">{similarCases.length} Saved</Badge>
            </div>
            <p className="text-xs text-[#475569]">
              <strong>Reference Only:</strong> Visually similar retinal images
              do not establish diagnostic equivalence.
            </p>
            {similarCases.length === 0 ? (
              <p className="text-xs text-[#64748B]">
                No similar cases persisted for this screening.
              </p>
            ) : (
              <div className="space-y-2.5">
                {similarCases.map((sc, idx) => (
                  <div
                    key={String(sc.case_id ?? idx)}
                    className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-bold text-[#0F172A]">
                        #{String(sc.retrieval_rank ?? idx + 1)} • {String(sc.case_id ?? "")}
                      </span>
                      <Badge tone="primary">
                        Cosine {((Number(sc.similarity_score ?? 0)) * 100).toFixed(1)}%
                      </Badge>
                    </div>
                    <div className="flex items-center gap-1.5 text-[#475569]">
                      <FileText className="h-3.5 w-3.5 text-[#2563EB]" aria-hidden="true" />
                      <span>
                        {String(sc.dataset_name ?? "Reference")} • Grade{" "}
                        {sc.icdr_grade !== null && sc.icdr_grade !== undefined
                          ? String(sc.icdr_grade)
                          : "N/A"}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card padding="md" className="space-y-3">
            <div className="flex items-center gap-2 border-b border-[#E2E8F0] pb-3">
              <Clock className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
              <h2 className="text-base font-bold text-[#0F172A]">
                Processing Timeline Events
              </h2>
            </div>
            <ol className="space-y-2.5 border-l-2 border-[#E2E8F0] pl-3.5 text-xs">
              {detail.events.map((ev) => (
                <li key={ev.event_id}>
                  <span className="font-mono font-bold text-[#2563EB] block">
                    {ev.event_type} ({ev.status})
                  </span>
                  <span className="text-[#334155] block">{ev.detail}</span>
                  <span className="text-[11px] text-[#64748B]">
                    {ev.occurred_at.slice(0, 19).replace("T", " ")}
                  </span>
                </li>
              ))}
            </ol>
          </Card>
        </div>
      </div>
    </div>
  );
}
