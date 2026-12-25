"use client";

import React, { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Calendar,
  Clock,
  Cpu,
  Database,
  Eye,
  ScanEye,
  Search,
  ShieldAlert,
} from "lucide-react";
import { formatRoleLabel, useOptionalAuth } from "@/components/auth/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input } from "@/components/ui/Input";
import { LoadingState } from "@/components/ui/LoadingState";
import { Select } from "@/components/ui/Select";
import { StageIndicator } from "@/components/ui/StageIndicator";
import { StatCard } from "@/components/ui/StatCard";
import { DrDistributionChart } from "@/components/dashboard/DrDistributionChart";
import { ICDR_STAGES } from "@/constants/icdr";
import { fetchBackendHealth } from "@/lib/api/analysis";
import { ApiClientError } from "@/lib/api/client";
import { fetchMyScans } from "@/lib/api/scans";
import type { HealthResponse, ScanSummaryItem } from "@/lib/api/types";
import { useRealAnalyses } from "@/lib/real-analysis-store";
import { DASHBOARD_QUICK_ACTIONS } from "@/mock-data/dashboard";
import type { IcdrGrade } from "@/types/retinal";

interface DashboardRecordRow {
  id: string;
  refLabel: string;
  href: string;
  fileName: string;
  eyeSide: string;
  patientRef: string;
  grade: IcdrGrade;
  gradeLabel: string;
  confidencePct: number;
  needsReview: boolean;
  statusTone: "success" | "warning";
  statusLabel: string;
  sourceBadge: "Persisted" | "Session";
  timingOrDate: string;
}

function toValidGrade(grade: number | null | undefined): IcdrGrade {
  if (grade === 1 || grade === 2 || grade === 3 || grade === 4) return grade;
  return 0;
}

function DashboardContent() {
  const auth = useOptionalAuth();
  const realAnalyses = useRealAnalyses();

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [persistedScanCount, setPersistedScanCount] = useState<number | null>(null);
  const [persistedScans, setPersistedScans] = useState<ScanSummaryItem[]>([]);

  const [search, setSearch] = useState("");
  const [stageFilter, setStageFilter] = useState("ALL");

  useEffect(() => {
    const controller = new AbortController();
    fetchBackendHealth(controller.signal)
      .then((res) => {
        setHealth(res);
        setHealthError(null);
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setHealthError(
          err instanceof Error
            ? err.message
            : "Backend health check failed."
        );
      })
      .finally(() => setHealthLoading(false));

    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!auth?.user) {
      return;
    }
    const controller = new AbortController();
    fetchMyScans({ limit: 50 }, controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) {
          setPersistedScans(res.items || []);
          setPersistedScanCount(
            typeof res.total === "number" ? res.total : res.items.length
          );
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setPersistedScans([]);
          setPersistedScanCount(null);
        }
      });
    return () => controller.abort();
  }, [auth?.user]);

  const todayDisplay = useMemo(
    () =>
      new Intl.DateTimeFormat("en-US", {
        weekday: "short",
        month: "short",
        day: "numeric",
        year: "numeric",
      }).format(new Date()),
    []
  );

  const visiblePersistedScanCount = auth?.user ? persistedScanCount : null;

  // Combine persisted PostgreSQL records and unsynced current-session runs cleanly without double-counting.
  const combinedRecords = useMemo<DashboardRecordRow[]>(() => {
    const activeScans = auth?.user ? persistedScans : [];
    const seenAnalysisIds = new Set<string>();
    const rows: DashboardRecordRow[] = [];

    for (const item of realAnalyses) {
      const pred = item.response.analysis.prediction;
      if (item.response.persisted_analysis_id) {
        seenAnalysisIds.add(String(item.response.persisted_analysis_id));
      }
      const isPersisted = Boolean(
        item.response.persisted_analysis_id || item.response.scan_ref
      );
      rows.push({
        id: item.id,
        refLabel: item.response.analysis_ref || item.response.scan_ref || item.id,
        href: `/analysis/${item.id}`,
        fileName: item.context.fileName,
        eyeSide: item.context.eyeSide,
        patientRef:
          item.context.patientId || item.response.patient_ref || "",
        grade: pred.predicted_grade,
        gradeLabel: pred.predicted_label,
        confidencePct: pred.confidence_percentage,
        needsReview:
          item.localReviewStatus === "Pending Review" ||
          pred.confidence_percentage < 70 ||
          pred.predicted_grade >= 3,
        statusTone: item.response.status === "partial" ? "warning" : "success",
        statusLabel:
          item.response.status === "partial" ? "Partial" : "Completed",
        sourceBadge: isPersisted ? "Persisted" : "Session",
        timingOrDate: `${item.response.processing_duration_ms.toFixed(0)} ms`,
      });
    }

    for (const scan of activeScans) {
      if (!scan.latest_analysis_id) continue;
      const aid = String(scan.latest_analysis_id);
      if (seenAnalysisIds.has(aid)) continue;
      seenAnalysisIds.add(aid);

      const grade = toValidGrade(scan.predicted_grade);
      const confidence =
        typeof scan.confidence_percentage === "number"
          ? scan.confidence_percentage
          : 0;

      rows.push({
        id: aid,
        refLabel: scan.latest_analysis_ref || scan.scan_ref,
        href: `/analysis/${aid}`,
        fileName: scan.original_filename,
        eyeSide: scan.eye_side || "OD",
        patientRef: scan.patient_ref,
        grade,
        gradeLabel: scan.predicted_label || ICDR_STAGES[grade].shortName,
        confidencePct: confidence,
        needsReview: confidence < 70 || grade >= 3,
        statusTone:
          scan.latest_analysis_status === "partial" ? "warning" : "success",
        statusLabel:
          scan.latest_analysis_status === "partial" ? "Partial" : "Completed",
        sourceBadge: "Persisted",
        timingOrDate: scan.uploaded_at.slice(0, 10),
      });
    }

    return rows;
  }, [auth?.user, persistedScans, realAnalyses]);

  const pendingReviewCount = combinedRecords.filter((r) => r.needsReview).length;
  const highRiskCount = combinedRecords.filter((r) => r.grade >= 3).length;

  const gradeDistribution = useMemo(
    () =>
      ICDR_STAGES.map((stage) => {
        const count = combinedRecords.filter(
          (r) => r.grade === stage.grade
        ).length;
        const pct =
          combinedRecords.length > 0
            ? (count / combinedRecords.length) * 100
            : 0;
        return { stage, count, pct };
      }),
    [combinedRecords]
  );

  const filteredScans = useMemo(() => {
    const q = search.trim().toLowerCase();
    return combinedRecords.filter((row) => {
      const matchesQuery =
        !q ||
        row.refLabel.toLowerCase().includes(q) ||
        row.fileName.toLowerCase().includes(q) ||
        row.patientRef.toLowerCase().includes(q);
      const matchesStage =
        stageFilter === "ALL" || String(row.grade) === stageFilter;
      return matchesQuery && matchesStage;
    });
  }, [combinedRecords, search, stageFilter]);

  const recentColumns: DataTableColumn<DashboardRecordRow>[] = [
    {
      key: "id",
      header: "Ref",
      render: (row) => (
        <span className="font-mono text-xs font-semibold text-[#2563EB] whitespace-nowrap">
          {row.refLabel}
        </span>
      ),
    },
    {
      key: "file",
      header: "Fundus File",
      render: (row) => (
        <span className="block max-w-[140px] truncate font-medium text-[#0F172A]">
          {row.fileName}
        </span>
      ),
    },
    {
      key: "eye",
      header: "Eye",
      render: (row) => (
        <span className="text-xs text-[#475569] whitespace-nowrap">
          {row.eyeSide}
        </span>
      ),
    },
    {
      key: "stage",
      header: "DR Stage",
      render: (row) => (
        <StageIndicator
          grade={row.grade}
          label={ICDR_STAGES[row.grade].shortName}
          tone={ICDR_STAGES[row.grade].tone}
        />
      ),
    },
    {
      key: "confidence",
      header: "Conf.",
      render: (row) => (
        <span className="font-mono text-xs font-medium text-[#0F172A] whitespace-nowrap">
          {row.confidencePct.toFixed(1)}%
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (row) => (
        <Badge tone={row.statusTone}>{row.statusLabel}</Badge>
      ),
    },
    {
      key: "action",
      header: "Action",
      render: (row) => (
        <Link
          href={row.href}
          className="inline-flex items-center gap-1 rounded-lg border border-[#E2E8F0] bg-white px-2.5 py-1 text-xs font-medium text-[#0F172A] hover:border-[#2563EB] hover:text-[#2563EB] whitespace-nowrap"
        >
          <Eye className="h-3.5 w-3.5" aria-hidden="true" />
          Open
        </Link>
      ),
    },
  ];

  const hasPersistedData =
    visiblePersistedScanCount !== null && visiblePersistedScanCount > 0;

  return (
    <div className="space-y-6">
      {/* A. Welcome Header */}
      <Card padding="md" className="bg-white">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2 mb-1.5">
              <Badge tone={health?.model.ready ? "success" : healthError ? "danger" : "neutral"}>
                {health?.model.ready
                  ? "FastAPI Backend Connected"
                  : healthError
                    ? "FastAPI Unreachable"
                    : "Connecting Backend"}
              </Badge>
              <span className="inline-flex items-center gap-1.5 text-xs font-medium text-[#475569]">
                <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                {todayDisplay}
              </span>
            </div>
            <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-[#0F172A]">
              PredictRX Retina Workspace
              {auth?.user ? ` — ${auth.user.full_name}` : ""}
            </h1>
            {auth?.user?.roles && auth.user.roles.length > 0 && (
              <p className="mt-0.5 text-xs font-semibold text-[#2563EB]">
                Role: {auth.user.roles.map(formatRoleLabel).join(", ")}
              </p>
            )}
            <p className="mt-1 text-sm text-[#475569]">
              Monitor live FastAPI model health, Railway PostgreSQL records, and
              retinal screening analytics.
            </p>
          </div>

          <Link
            href="/analyze"
            className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-[#2563EB] px-5 text-sm font-semibold text-white hover:bg-[#1D4ED8] shadow-sm transition-colors shrink-0"
          >
            <ScanEye className="h-4 w-4" aria-hidden="true" />
            Analyze New Image
          </Link>
        </div>
      </Card>

      {/* B. Unified Clinical & PostgreSQL Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          label={hasPersistedData ? "Total Analyses" : "Session Analyses"}
          value={combinedRecords.length}
          sublabel={
            hasPersistedData
              ? "PostgreSQL + active session runs"
              : "Real API runs this session"
          }
          accent="primary"
          icon={<ScanEye className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          label={hasPersistedData ? "HITL / Pending Review" : "Session Pending Review"}
          value={pendingReviewCount}
          sublabel="Flagged for clinician review"
          accent="warning"
          icon={<Clock className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          label={hasPersistedData ? "VTDR Flags (G3–G4)" : "Session VTDR (G3–G4)"}
          value={highRiskCount}
          sublabel="High-severity DR detections"
          accent="danger"
          icon={<ShieldAlert className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          label="PostgreSQL Database"
          value={
            healthLoading
              ? "..."
              : visiblePersistedScanCount !== null
                ? visiblePersistedScanCount
                : health?.database?.connected
                  ? "Connected"
                  : health?.database?.configured
                    ? "Offline"
                    : "Session Only"
          }
          sublabel={
            visiblePersistedScanCount !== null
              ? "Persisted scans in Railway DB"
              : health?.database?.connected
                ? "Railway PostgreSQL 16 connected"
                : "In-memory session persistence"
          }
          accent={health?.database?.connected ? "success" : "warning"}
          icon={<Database className="h-5 w-5" aria-hidden="true" />}
        />
      </div>

      {/* C. ICDR Distribution & Live FastAPI Health Status */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7">
          <DrDistributionChart
            bins={gradeDistribution}
            title="5-Stage ICDR Prediction Distribution"
            subtitle={
              hasPersistedData
                ? "Aggregated across your persisted Railway PostgreSQL scans and current session"
                : "Counts reflect actual FastAPI predictions executed in your current browser session"
            }
            badgeText={
              combinedRecords.length > 0
                ? `${combinedRecords.length} Scan${combinedRecords.length === 1 ? "" : "s"}`
                : "No Scans Yet"
            }
          />
        </div>

        <div className="lg:col-span-5">
          <Card padding="md" className="h-full flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between gap-2 pb-3.5 mb-3.5 border-b border-[#E2E8F0]">
                <div className="flex items-center gap-2">
                  <Cpu className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
                  <h2 className="text-base font-bold text-[#0F172A]">
                    Live Backend &amp; Model Status
                  </h2>
                </div>
                <Badge
                  tone={
                    healthLoading
                      ? "neutral"
                      : health?.model.ready
                        ? "success"
                        : health
                          ? "warning"
                          : "danger"
                  }
                >
                  {healthLoading
                    ? "Checking..."
                    : health?.model.ready
                      ? "Connected & Ready"
                      : health
                        ? "Degraded"
                        : "Unavailable"}
                </Badge>
              </div>

              {healthError ? (
                <div
                  role="alert"
                  className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#991B1B]"
                >
                  {healthError}
                </div>
              ) : health ? (
                <div className="space-y-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2.5">
                    <span className="font-semibold text-[#334155]">
                      Active Variant
                    </span>
                    <Badge tone={health.model.ready ? "success" : "warning"}>
                      {health.model.active_variant} ({health.model.status})
                    </Badge>
                  </div>
                  <div className="flex items-center justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2.5">
                    <span className="font-semibold text-[#334155]">
                      Execution Device
                    </span>
                    <Badge tone="primary">
                      {health.device.resolved.toUpperCase()} ({health.device.device_name})
                    </Badge>
                  </div>
                  <div className="flex items-center justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2.5">
                    <span className="font-semibold text-[#334155]">
                      Available Checkpoints
                    </span>
                    <span className="font-mono text-[11px] font-semibold text-[#0F172A]">
                      {Object.entries(health.model.available_variants)
                        .filter(([, ok]) => ok)
                        .map(([k]) => k)
                        .join(", ") || "None"}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2.5">
                    <span className="font-semibold text-[#334155]">
                      Unified Orchestration API
                    </span>
                    <Badge tone="success">POST /api/v1/analysis</Badge>
                  </div>
                </div>
              ) : (
                <div className="text-xs text-[#475569] py-4">
                  Querying GET /api/v1/health...
                </div>
              )}
            </div>

            <p className="mt-4 pt-3 border-t border-[#E2E8F0] text-xs text-[#475569] leading-relaxed">
              Live telemetry combines{" "}
              <code className="font-mono">GET /api/v1/health</code> with
              persisted Railway PostgreSQL scan analytics.
            </p>
          </Card>
        </div>
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {DASHBOARD_QUICK_ACTIONS.map((action) => (
          <Link key={action.id} href={action.href} className="group block">
            <Card
              padding="md"
              className="h-full flex flex-col justify-between group-hover:border-[#2563EB] transition-colors"
            >
              <div>
                <div className="flex items-center justify-between gap-2 mb-2">
                  <Badge tone="primary">{action.badgeText}</Badge>
                  <ArrowRight
                    className="h-4 w-4 text-[#475569] group-hover:text-[#2563EB] transition-colors"
                    aria-hidden="true"
                  />
                </div>
                <h3 className="text-sm font-bold text-[#0F172A]">
                  {action.title}
                </h3>
                <p className="mt-1 text-xs text-[#475569] leading-relaxed">
                  {action.description}
                </p>
              </div>
            </Card>
          </Link>
        ))}
      </div>

      {/* D. Recent Persisted & Session Analyses */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        <div className="xl:col-span-8 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-[#0F172A]">
                Recent Retinal Analyses
              </h2>
              <p className="text-xs text-[#475569]">
                Persisted Railway PostgreSQL records and current session predictions
              </p>
            </div>
            <Link
              href="/history"
              className="text-xs font-semibold text-[#2563EB] hover:underline"
            >
              Full Scan History →
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
            <div className="sm:col-span-7">
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search Analysis Ref or File Name..."
                leftAddon={<Search className="h-4 w-4" aria-hidden="true" />}
              />
            </div>
            <div className="sm:col-span-5">
              <Select
                aria-label="Filter by DR stage"
                value={stageFilter}
                onChange={(e) => setStageFilter(e.target.value)}
                options={[
                  { value: "ALL", label: "All Stages" },
                  ...ICDR_STAGES.map((s) => ({
                    value: String(s.grade),
                    label: `G${s.grade}: ${s.shortName}`,
                  })),
                ]}
              />
            </div>
          </div>

          <DataTable
            columns={recentColumns}
            data={filteredScans}
            rowKey={(row) => row.id}
            emptyState={
              <EmptyState
                title="No retinal analyses yet"
                description="Run a retinal scan on the Analyze page to display real ICDR predictions, Grad-CAM maps, Visual RAG matches, and Clinical RAG citations."
                action={
                  <div className="flex gap-2">
                    {combinedRecords.length > 0 && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          setSearch("");
                          setStageFilter("ALL");
                        }}
                      >
                        Reset Filters
                      </Button>
                    )}
                    <Link
                      href="/analyze"
                      className="inline-flex h-9 items-center rounded-xl bg-[#2563EB] px-4 text-xs font-semibold text-white hover:bg-[#1D4ED8]"
                    >
                      Go to Analyze
                    </Link>
                  </div>
                }
              />
            }
          />
        </div>

        {/* E. Recent Activity Timeline */}
        <Card padding="md" className="xl:col-span-4">
          <div className="flex items-center justify-between gap-2 pb-3.5 mb-4 border-b border-[#E2E8F0]">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
              <h2 className="text-base font-bold text-[#0F172A]">
                Recent Activity
              </h2>
            </div>
            <Badge tone={hasPersistedData ? "success" : "neutral"}>
              {hasPersistedData ? "DB + Live" : "Live Session"}
            </Badge>
          </div>

          {combinedRecords.length === 0 ? (
            <p className="text-xs text-[#475569] leading-relaxed">
              No analysis activity recorded yet. Submit a retinal fundus scan to
              track validation, inference, and retrieval results here.
            </p>
          ) : (
            <ol className="relative border-l border-[#E2E8F0] ml-2 space-y-4">
              {combinedRecords.slice(0, 5).map((act) => (
                <li key={act.id} className="pl-5 relative">
                  <span
                    aria-hidden="true"
                    className={`absolute -left-1.5 top-1.5 h-3 w-3 rounded-full border-2 border-white ${
                      act.statusTone === "warning"
                        ? "bg-[#F59E0B]"
                        : "bg-[#10B981]"
                    }`}
                  />
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-[#0F172A] truncate">
                      {act.fileName}
                    </span>
                    <span className="font-mono text-[11px] text-[#475569] whitespace-nowrap">
                      {act.timingOrDate}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-[#475569] leading-relaxed">
                    Grade {act.grade} ({act.gradeLabel}) •{" "}
                    {act.confidencePct.toFixed(1)}%
                  </p>
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  return (
    <Suspense fallback={<LoadingState title="Loading clinical dashboard..." />}>
      <DashboardContent />
    </Suspense>
  );
}
