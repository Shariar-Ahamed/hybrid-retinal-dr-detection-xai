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
import type { HealthResponse } from "@/lib/api/types";
import {
  useRealAnalyses,
  type StoredRealAnalysis,
} from "@/lib/real-analysis-store";
import { DASHBOARD_QUICK_ACTIONS } from "@/mock-data/dashboard";

function DashboardContent() {
  const auth = useOptionalAuth();
  const realAnalyses = useRealAnalyses();

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [persistedScanCount, setPersistedScanCount] = useState<number | null>(null);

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
          setPersistedScanCount(
            typeof res.total === "number" ? res.total : res.items.length
          );
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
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

  const sessionPendingCount = realAnalyses.filter(
    (a) => a.localReviewStatus === "Pending Review"
  ).length;
  const sessionHighRiskCount = realAnalyses.filter(
    (a) => a.response.analysis.prediction.predicted_grade >= 3
  ).length;

  const gradeDistribution = useMemo(
    () =>
      ICDR_STAGES.map((stage) => {
        const count = realAnalyses.filter(
          (a) => a.response.analysis.prediction.predicted_grade === stage.grade
        ).length;
        const pct =
          realAnalyses.length > 0 ? (count / realAnalyses.length) * 100 : 0;
        return { stage, count, pct };
      }),
    [realAnalyses]
  );

  const filteredScans = useMemo(() => {
    const q = search.trim().toLowerCase();
    return realAnalyses.filter((item) => {
      const pred = item.response.analysis.prediction;
      const matchesQuery =
        !q ||
        item.id.toLowerCase().includes(q) ||
        item.context.fileName.toLowerCase().includes(q) ||
        (item.context.patientId || "").toLowerCase().includes(q) ||
        (item.context.patientLabel || "").toLowerCase().includes(q);
      const matchesStage =
        stageFilter === "ALL" || String(pred.predicted_grade) === stageFilter;
      return matchesQuery && matchesStage;
    });
  }, [realAnalyses, search, stageFilter]);

  const recentColumns: DataTableColumn<StoredRealAnalysis>[] = [
    {
      key: "id",
      header: "Request ID",
      render: (row) => (
        <span className="font-mono text-xs font-bold text-[#2563EB]">
          {row.id}
        </span>
      ),
    },
    {
      key: "file",
      header: "Fundus File",
      render: (row) => (
        <span className="font-semibold text-[#0F172A] whitespace-nowrap">
          {row.context.fileName}
        </span>
      ),
    },
    {
      key: "eye",
      header: "Eye",
      render: (row) => (
        <span className="text-xs text-[#475569] whitespace-nowrap">
          {row.context.eyeSide}
        </span>
      ),
    },
    {
      key: "stage",
      header: "Predicted DR Stage",
      render: (row) => {
        const grade = row.response.analysis.prediction.predicted_grade;
        return (
          <StageIndicator
            grade={grade}
            label={ICDR_STAGES[grade].shortName}
            tone={ICDR_STAGES[grade].tone}
          />
        );
      },
    },
    {
      key: "confidence",
      header: "Confidence",
      render: (row) => (
        <span className="font-mono text-xs font-semibold text-[#0F172A]">
          {row.response.analysis.prediction.confidence_percentage.toFixed(1)}%
        </span>
      ),
    },
    {
      key: "status",
      header: "API Status",
      render: (row) => (
        <Badge
          tone={row.response.status === "partial" ? "warning" : "success"}
        >
          {row.response.status === "partial" ? "Partial" : "Completed"}
        </Badge>
      ),
    },
    {
      key: "action",
      header: "Action",
      render: (row) => (
        <Link
          href={`/analysis/${row.id}`}
          className="inline-flex items-center gap-1 rounded-lg border border-[#E2E8F0] bg-white px-2.5 py-1 text-xs font-semibold text-[#0F172A] hover:border-[#2563EB] hover:text-[#2563EB]"
        >
          <Eye className="h-3.5 w-3.5" aria-hidden="true" />
          Open
        </Link>
      ),
    },
  ];

  const visiblePersistedScanCount = auth?.user ? persistedScanCount : null;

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
              Monitor live FastAPI model health and review retinal analyses run
              during this browser session.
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

      {/* B. Session & Persistence Metrics (Strictly real session data — never fabricated DB counts) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          label="Session Analyses"
          value={realAnalyses.length}
          sublabel="Real API runs this session"
          accent="primary"
          icon={<ScanEye className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          label="Session Pending Review"
          value={sessionPendingCount}
          sublabel="Unreviewed session scans"
          accent="warning"
          icon={<Clock className="h-5 w-5" aria-hidden="true" />}
        />
        <StatCard
          label="Session VTDR (G3–G4)"
          value={sessionHighRiskCount}
          sublabel="High-severity flags this session"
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

      {/* C. Session ICDR Distribution & Live FastAPI Health Status */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7">
          <DrDistributionChart
            bins={gradeDistribution}
            title="Session Prediction Distribution (5-Stage ICDR)"
            subtitle="Counts reflect actual FastAPI predictions executed in your current browser session"
            badgeText={
              realAnalyses.length > 0
                ? `${realAnalyses.length} Session Scan${realAnalyses.length === 1 ? "" : "s"}`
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
              Live status reflects <code className="font-mono">GET /api/v1/health</code>.
              Historical database analytics require a future backend persistence phase.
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

      {/* D. Recent Session Analyses */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        <div className="xl:col-span-8 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-[#0F172A]">
                Recent Session Analyses (Real FastAPI Outputs)
              </h2>
              <p className="text-xs text-[#475569]">
                Actual predictions generated in your current browser session
              </p>
            </div>
            <Link
              href="/history"
              className="text-xs font-semibold text-[#2563EB] hover:underline"
            >
              Session History →
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
            <div className="sm:col-span-7">
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search Request ID or File Name..."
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
                title="No live session analyses yet"
                description="Run a retinal scan on the Analyze page to display real ICDR predictions, Grad-CAM maps, Visual RAG matches, and Clinical RAG citations."
                action={
                  <div className="flex gap-2">
                    {realAnalyses.length > 0 && (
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

        {/* E. Recent Session Activity */}
        <Card padding="md" className="xl:col-span-4">
          <div className="flex items-center justify-between gap-2 pb-3.5 mb-4 border-b border-[#E2E8F0]">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
              <h2 className="text-base font-bold text-[#0F172A]">
                Session Activity
              </h2>
            </div>
            <Badge tone="neutral">Live Session</Badge>
          </div>

          {realAnalyses.length === 0 ? (
            <p className="text-xs text-[#475569] leading-relaxed">
              No analysis activity recorded in this session yet. Submit a
              retinal fundus scan to track validation, inference, and retrieval
              timings here.
            </p>
          ) : (
            <ol className="relative border-l border-[#E2E8F0] ml-2 space-y-4">
              {realAnalyses.slice(0, 5).map((act) => {
                const pred = act.response.analysis.prediction;
                return (
                  <li key={act.id} className="pl-5 relative">
                    <span
                      aria-hidden="true"
                      className={`absolute -left-1.5 top-1.5 h-3 w-3 rounded-full border-2 border-white ${
                        act.response.status === "partial"
                          ? "bg-[#F59E0B]"
                          : "bg-[#10B981]"
                      }`}
                    />
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-[#0F172A] truncate">
                        {act.context.fileName}
                      </span>
                      <span className="font-mono text-[11px] text-[#475569] whitespace-nowrap">
                        {act.response.processing_duration_ms.toFixed(0)} ms
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-[#475569] leading-relaxed">
                      Grade {pred.predicted_grade} ({pred.predicted_label}) •{" "}
                      {pred.confidence_percentage.toFixed(1)}%
                    </p>
                  </li>
                );
              })}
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
