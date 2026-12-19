"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Eye, FileDown, Loader2 } from "lucide-react";
import { useOptionalAuth } from "@/components/auth/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/EmptyState";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { StageIndicator } from "@/components/ui/StageIndicator";
import { ICDR_STAGES } from "@/constants/icdr";
import {
  downloadAdHocReportPdf,
  downloadPersistedAnalysisPdf,
  fetchMyScans,
} from "@/lib/api/scans";
import type { ScanSummaryItem } from "@/lib/api/types";
import { useRealAnalyses } from "@/lib/real-analysis-store";
import type { IcdrGrade } from "@/types/retinal";

interface ClinicalReportRow {
  id: string;
  analysisId: string;
  source: "persisted" | "session";
  patientName: string;
  patientRef: string;
  eyeSide: string;
  generatedAt: string;
  grade: IcdrGrade;
  confidencePct: number;
  statusLabel: string;
  clinicalSummary?: string;
  citations?: string[];
  originalImageB64?: string | null;
  gradcamOverlayB64?: string | null;
}

function toDrGrade(raw: number | null | undefined): IcdrGrade {
  if (raw === 1 || raw === 2 || raw === 3 || raw === 4) return raw;
  return 0;
}

export default function ReportsPage() {
  const auth = useOptionalAuth();
  const realSessionAnalyses = useRealAnalyses();

  const [persistedScans, setPersistedScans] = useState<ScanSummaryItem[]>([]);
  const [loadingPersisted, setLoadingPersisted] = useState(false);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [previewReport, setPreviewReport] = useState<ClinicalReportRow | null>(null);

  useEffect(() => {
    if (!auth?.user) {
      return;
    }
    const controller = new AbortController();
    Promise.resolve()
      .then(() => {
        if (!controller.signal.aborted) setLoadingPersisted(true);
        return fetchMyScans({ limit: 50 }, controller.signal);
      })
      .then((res) => {
        if (!controller.signal.aborted) setPersistedScans(res.items || []);
      })
      .catch(() => {
        if (!controller.signal.aborted) setPersistedScans([]);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingPersisted(false);
      });
    return () => controller.abort();
  }, [auth?.user]);

  const reportRows = useMemo<ClinicalReportRow[]>(() => {
    const rows: ClinicalReportRow[] = [];
    const seenIds = new Set<string>();
    const activeScans = auth?.user ? persistedScans : [];

    for (const scan of activeScans) {
      if (!scan.latest_analysis_id) continue;
      const aid = String(scan.latest_analysis_id);
      seenIds.add(aid);
      rows.push({
        id: scan.latest_analysis_ref || scan.scan_ref,
        analysisId: aid,
        source: "persisted",
        patientName: scan.patient_display_name,
        patientRef: scan.patient_ref,
        eyeSide: scan.eye_side || "Unspecified",
        generatedAt: scan.uploaded_at.slice(0, 10),
        grade: toDrGrade(scan.predicted_grade),
        confidencePct: Number(scan.confidence_percentage ?? 0),
        statusLabel:
          scan.latest_analysis_status === "completed"
            ? "Persisted (DB)"
            : scan.latest_analysis_status || "Completed",
      });
    }

    for (const item of realSessionAnalyses) {
      if (seenIds.has(item.id)) continue;
      const pred = item.response.analysis.prediction;
      rows.push({
        id: item.response.request_id,
        analysisId: item.id,
        source: item.response.persisted_analysis_id ? "persisted" : "session",
        patientName: item.context.patientLabel || "De-Identified Session",
        patientRef: item.context.patientId || "SESSION",
        eyeSide: item.context.eyeSide,
        generatedAt: item.createdAt.slice(0, 10),
        grade: toDrGrade(pred.predicted_grade),
        confidencePct: Number(pred.confidence_percentage ?? pred.confidence * 100),
        statusLabel: item.localReviewStatus,
        clinicalSummary: item.response.analysis.clinical_evidence.answer ?? undefined,
        citations: item.response.analysis.clinical_evidence.citations.map(
          (c) => c.citation_id || c.document_id
        ),
        originalImageB64: item.context.imagePreviewUrl,
        gradcamOverlayB64:
          item.response.analysis.explainability.gradcam?.overlay_data_url ?? null,
      });
    }

    return rows;
  }, [auth?.user, persistedScans, realSessionAnalyses]);

  const handleDownloadPdf = async (row: ClinicalReportRow) => {
    if (downloadingId) return;
    setDownloadError(null);
    setDownloadingId(row.analysisId);
    try {
      if (row.source === "persisted") {
        await downloadPersistedAnalysisPdf(
          row.analysisId,
          `${row.id}_Clinical_Report.pdf`
        );
      } else {
        await downloadAdHocReportPdf(
          {
            analysis_id: row.id,
            patient_name: row.patientName,
            patient_id: row.patientRef,
            eye_side: row.eyeSide,
            predicted_grade: row.grade,
            grade_name: ICDR_STAGES[row.grade].name,
            confidence_pct: row.confidencePct,
            clinical_summary: row.clinicalSummary || "",
            citations: row.citations || [],
            original_image_b64: row.originalImageB64 ?? null,
            gradcam_overlay_b64: row.gradcamOverlayB64 ?? null,
          },
          `${row.id}_Clinical_Report.pdf`
        );
      }
    } catch (err) {
      setDownloadError(
        err instanceof Error
          ? err.message
          : "Unable to generate PDF report from backend."
      );
    } finally {
      setDownloadingId(null);
    }
  };

  const columns: DataTableColumn<ClinicalReportRow>[] = [
    {
      key: "id",
      header: "Report ID",
      render: (r) => (
        <span className="font-mono text-xs font-bold text-[#2563EB]">
          {r.id}
        </span>
      ),
    },
    {
      key: "patient",
      header: "Patient",
      render: (r) => (
        <div>
          <p className="font-semibold text-[#0F172A]">{r.patientName}</p>
          <p className="text-xs text-[#64748B]">
            {r.patientRef} • {r.eyeSide}
          </p>
        </div>
      ),
    },
    {
      key: "date",
      header: "Report Date",
      render: (r) => (
        <span className="font-mono text-xs text-[#475569]">
          {r.generatedAt}
        </span>
      ),
    },
    {
      key: "stage",
      header: "ICDR Grade",
      render: (r) => (
        <StageIndicator
          grade={r.grade}
          label={ICDR_STAGES[r.grade].shortName}
          tone={ICDR_STAGES[r.grade].tone}
        />
      ),
    },
    {
      key: "review",
      header: "Record Source",
      render: (r) => (
        <Badge tone={r.source === "persisted" ? "success" : "primary"}>
          {r.statusLabel}
        </Badge>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      render: (r) => (
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setPreviewReport(r)}
          >
            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
            Preview
          </Button>
          <Button
            variant="primary"
            size="sm"
            disabled={downloadingId === r.analysisId}
            onClick={() => handleDownloadPdf(r)}
          >
            {downloadingId === r.analysisId ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <FileDown className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            Download PDF
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Clinical Triage Reports"
        description="Inspect completed screening records and export ReportLab PDF clinical triage certificates directly from the backend."
        badgeText="ReportLab PDF"
      />

      {downloadError && (
        <div
          role="alert"
          className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-xs text-[#991B1B]"
        >
          {downloadError}
        </div>
      )}

      {loadingPersisted ? (
        <div className="rounded-2xl border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#475569]">
          Loading persisted screening reports...
        </div>
      ) : reportRows.length === 0 ? (
        <EmptyState
          title="No screening reports available yet"
          description="Run a retinal scan on the Analyze page (or sign in to load your persisted PostgreSQL scans) to preview and download ReportLab PDF certificates."
          action={
            <Link href="/analyze">
              <Button variant="primary" size="sm">
                Start New Screening
              </Button>
            </Link>
          }
        />
      ) : (
        <DataTable
          columns={columns}
          data={reportRows}
          rowKey={(r) => r.analysisId}
        />
      )}

      <Modal
        open={previewReport !== null}
        onClose={() => setPreviewReport(null)}
        title={previewReport ? `Clinical Report ${previewReport.id}` : ""}
        subtitle="AI-assisted screening summary — verify with qualified ophthalmologist"
      >
        {previewReport && (
          <div className="space-y-4 text-xs text-[#334155]">
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-2">
              <div className="flex justify-between">
                <span className="text-[#64748B]">Patient:</span>
                <span className="font-bold text-[#0F172A]">
                  {previewReport.patientName} ({previewReport.patientRef})
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#64748B]">Eye Laterality:</span>
                <span className="font-semibold text-[#0F172A]">
                  {previewReport.eyeSide}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#64748B]">ICDR Grade:</span>
                <span className="font-bold text-[#0F172A]">
                  Grade {previewReport.grade} ({ICDR_STAGES[previewReport.grade].name}) •{" "}
                  {previewReport.confidencePct.toFixed(1)}%
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#64748B]">Source:</span>
                <span className="font-semibold text-[#0F172A]">
                  {previewReport.statusLabel}
                </span>
              </div>
            </div>
            <div className="flex justify-between items-center pt-1">
              <Link
                href={`/analysis/${previewReport.analysisId}`}
                className="font-semibold text-[#2563EB] hover:underline"
              >
                Open Full Analysis ({previewReport.id})
              </Link>
              <div className="flex gap-2">
                <Button
                  variant="primary"
                  size="sm"
                  disabled={downloadingId === previewReport.analysisId}
                  onClick={() => handleDownloadPdf(previewReport)}
                >
                  <FileDown className="h-3.5 w-3.5" aria-hidden="true" />
                  Download PDF
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setPreviewReport(null)}
                >
                  Close
                </Button>
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
