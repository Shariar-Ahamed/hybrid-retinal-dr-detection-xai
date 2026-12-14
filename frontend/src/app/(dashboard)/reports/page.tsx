"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Eye, FileDown } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { StageIndicator } from "@/components/ui/StageIndicator";
import { DemoBanner } from "@/components/shared/DemoBanner";
import { ICDR_STAGES } from "@/constants/icdr";
import { MOCK_REPORTS } from "@/mock-data/workspace";
import type { ReportRecord } from "@/types/retinal";

export default function ReportsPage() {
  const [previewReport, setPreviewReport] = useState<ReportRecord | null>(null);

  const columns: DataTableColumn<ReportRecord>[] = [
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
            {r.patientId} • {r.eyeSide}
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
      header: "DR Stage (Demo)",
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
      header: "Review Status",
      render: (r) => (
        <Badge
          tone={
            r.reviewStatus === "Confirmed"
              ? "success"
              : r.reviewStatus === "Amended"
                ? "primary"
                : "warning"
          }
        >
          {r.reviewStatus}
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
            variant="ghost"
            size="sm"
            disabled
            title="Real PDF generation requires backend ReportLab service"
          >
            <FileDown className="h-3.5 w-3.5" aria-hidden="true" />
            PDF (Backend)
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Clinical Triage Reports"
        description="Preview demonstration screening reports. Real PDF export will connect to the backend ReportLab generator."
        badgeText="Demo Preview Only"
      />

      <DemoBanner message="PDF binary generation is disabled in frontend-only mode to avoid emitting fabricated clinical certificates. Use Preview to inspect the report layout." />

      <DataTable
        columns={columns}
        data={MOCK_REPORTS}
        rowKey={(r) => r.id}
      />

      <Modal
        open={previewReport !== null}
        onClose={() => setPreviewReport(null)}
        title={
          previewReport
            ? `Report ${previewReport.id} — Demonstration Preview`
            : ""
        }
        subtitle="Frontend layout preview only — not an official clinical PDF"
      >
        {previewReport && (
          <div className="space-y-4 text-xs text-[#334155]">
            <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3 text-[#92400E]">
              <strong>Demonstration Notice:</strong> Real PDF generation requires
              connecting to the backend ReportLab service.
            </div>
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-2">
              <div className="flex justify-between">
                <span className="text-[#64748B]">Patient:</span>
                <span className="font-bold text-[#0F172A]">
                  {previewReport.patientName} ({previewReport.patientId})
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#64748B]">Eye Laterality:</span>
                <span className="font-semibold text-[#0F172A]">
                  {previewReport.eyeSide}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#64748B]">Demo ICDR Grade:</span>
                <span className="font-bold text-[#0F172A]">
                  Grade {previewReport.grade} (
                  {ICDR_STAGES[previewReport.grade].name})
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#64748B]">Reviewer:</span>
                <span className="font-semibold text-[#0F172A]">
                  {previewReport.reviewerName}
                </span>
              </div>
            </div>
            <div className="flex justify-between items-center pt-1">
              <Link
                href={`/analysis/${previewReport.analysisId}`}
                className="font-semibold text-[#2563EB] hover:underline"
              >
                Open Linked Analysis ({previewReport.analysisId})
              </Link>
              <Button
                variant="primary"
                size="sm"
                onClick={() => setPreviewReport(null)}
              >
                Close Preview
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
