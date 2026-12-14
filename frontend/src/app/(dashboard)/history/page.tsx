"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Calendar, Clock, Filter, Search, ShieldAlert } from "lucide-react";
import { formatRoleLabel, useOptionalAuth } from "@/components/auth/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { Input } from "@/components/ui/Input";
import { LoadingState } from "@/components/ui/LoadingState";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { StageIndicator } from "@/components/ui/StageIndicator";
import { ICDR_STAGES } from "@/constants/icdr";
import { ApiClientError } from "@/lib/api/client";
import { fetchClinicPatients } from "@/lib/api/patients";
import { fetchMyScans, fetchPatientScans } from "@/lib/api/scans";
import type {
  ClinicPatientDirectoryItem,
  ScanHistoryResponse,
  ScanSummaryItem,
} from "@/lib/api/types";

const PAGE_LIMIT = 10;
const STAFF_ROLES = new Set(["clinic_admin", "ophthalmologist", "technician"]);

export default function HistoryPage() {
  const auth = useOptionalAuth();
  const user = auth?.user ?? null;

  const staffMemberships = (user?.clinic_memberships ?? []).filter(
    (m) => m.membership_status === "active" && STAFF_ROLES.has(m.role)
  );
  const isStaff = staffMemberships.length > 0;
  const isPatient = Boolean(
    user &&
      !isStaff &&
      (user.system_role === "patient" || user.roles.includes("patient"))
  );
  const isRestricted = Boolean(user && !isStaff && !isPatient);

  const [selectedClinicId, setSelectedClinicId] = useState("");
  const activeClinicId =
    selectedClinicId || staffMemberships[0]?.clinic_id || "";
  const [clinicPatients, setClinicPatients] = useState<
    ClinicPatientDirectoryItem[]
  >([]);
  const [selectedPatientId, setSelectedPatientId] = useState("");

  // Query & filter state
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [searchText, setSearchText] = useState("");
  const [offset, setOffset] = useState(0);

  const [historyData, setHistoryData] = useState<ScanHistoryResponse | null>(
    null
  );
  const [loading, setLoading] = useState(Boolean(isPatient || isStaff));
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  // Staff: load clinic patients when activeClinicId changes
  useEffect(() => {
    if (!isStaff || !activeClinicId) return;
    const controller = new AbortController();
    fetchClinicPatients(activeClinicId, controller.signal)
      .then((res) => {
        setClinicPatients(res.patients);
        setSelectedPatientId((prev) =>
          prev && res.patients.some((p) => p.patient_id === prev)
            ? prev
            : (res.patients[0]?.patient_id ?? "")
        );
        if (res.patients.length === 0) {
          setLoading(false);
          setHistoryData(null);
        }
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setClinicPatients([]);
        setError(
          err instanceof Error
            ? err.message
            : "Unable to load clinic patients."
        );
        setLoading(false);
      });
    return () => controller.abort();
  }, [isStaff, activeClinicId]);

  useEffect(() => {
    if (isRestricted || !user) return;
    if (isStaff && !selectedPatientId) return;

    const controller = new AbortController();
    const query = {
      clinicId: isStaff ? activeClinicId : undefined,
      status: statusFilter,
      dateFrom: dateFrom || undefined,
      dateTo: dateTo || undefined,
      limit: PAGE_LIMIT,
      offset,
    };

    const req = isPatient
      ? fetchMyScans(query, controller.signal)
      : fetchPatientScans(selectedPatientId, query, controller.signal);

    req
      .then((res) => {
        setHistoryData(res);
        setError(null);
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setError(
          err instanceof Error ? err.message : "Unable to load scan history."
        );
      })
      .finally(() => {
        setLoading(false);
      });

    return () => controller.abort();
  }, [
    isRestricted,
    user,
    isStaff,
    selectedPatientId,
    isPatient,
    activeClinicId,
    statusFilter,
    dateFrom,
    dateTo,
    offset,
    reloadKey,
  ]);

  const filteredItems = (historyData?.items ?? []).filter((item) => {
    const q = searchText.trim().toLowerCase();
    if (!q) return true;
    return (
      item.scan_ref.toLowerCase().includes(q) ||
      item.original_filename.toLowerCase().includes(q) ||
      (item.latest_analysis_ref || "").toLowerCase().includes(q)
    );
  });

  const columns: DataTableColumn<ScanSummaryItem>[] = [
    {
      key: "scan",
      header: "Scan Reference",
      render: (item) => (
        <div>
          <span className="font-mono text-xs font-bold text-[#2563EB] block">
            {item.scan_ref}
          </span>
          <span className="text-xs text-[#475569]">
            {item.original_filename}
          </span>
        </div>
      ),
    },
    {
      key: "uploaded",
      header: "Uploaded",
      render: (item) => (
        <span className="font-mono text-xs text-[#475569]">
          {item.uploaded_at.slice(0, 19).replace("T", " ")}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (item) => (
        <Badge
          tone={
            item.processing_status === "completed"
              ? "success"
              : item.processing_status === "partial"
                ? "warning"
                : item.processing_status === "failed"
                  ? "danger"
                  : "neutral"
          }
        >
          {item.processing_status}
        </Badge>
      ),
    },
    {
      key: "grade",
      header: "AI ICDR Grade",
      render: (item) =>
        item.predicted_grade !== null ? (
          <StageIndicator
            grade={item.predicted_grade}
            label={ICDR_STAGES[item.predicted_grade].shortName}
            tone={ICDR_STAGES[item.predicted_grade].tone}
          />
        ) : (
          <Badge tone="neutral">Restricted / N/A</Badge>
        ),
    },
    {
      key: "confidence",
      header: "Confidence",
      render: (item) => (
        <span className="font-mono text-xs font-semibold text-[#0F172A]">
          {item.confidence_percentage !== null
            ? `${item.confidence_percentage.toFixed(1)}%`
            : "—"}
        </span>
      ),
    },
    {
      key: "action",
      header: "Analysis",
      render: (item) =>
        item.latest_analysis_id ? (
          <Link
            href={`/analysis/${item.latest_analysis_id}`}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#2563EB] hover:underline whitespace-nowrap"
          >
            Open Result
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        ) : (
          <span className="text-xs text-[#64748B]">Pending</span>
        ),
    },
  ];

  if (auth?.status === "loading") {
    return (
      <LoadingState
        title="Loading patient screening history..."
        description="Fetching authorized scan records."
      />
    );
  }

  if (isRestricted && user) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Scan History & Timeline"
          description="Role-restricted patient screening records."
          badgeText={formatRoleLabel(user.roles[0])}
        />
        <Card padding="lg" className="border-[#FECACA] bg-[#FEF2F2]/60">
          <div className="flex items-start gap-3">
            <ShieldAlert
              className="h-5 w-5 text-[#B91C1C] shrink-0 mt-0.5"
              aria-hidden="true"
            />
            <div>
              <h2 className="text-base font-bold text-[#0F172A]">
                Identifiable Scan History Restricted
              </h2>
              <p className="mt-1 text-sm text-[#475569]">
                Your role does not permit viewing identifiable patient retinal
                scans or screening histories.
              </p>
            </div>
          </div>
        </Card>
      </div>
    );
  }

  const total = historyData?.total ?? 0;
  const hasPrev = offset > 0;
  const hasNext = offset + PAGE_LIMIT < total;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Patient Screening History & Timeline"
        description="Review persisted retinal fundus uploads, AI screening outcomes, consent versions, and operational milestones."
        badgeText="PostgreSQL / Persistent"
        actions={
          <Link
            href="/analyze"
            className="inline-flex h-10 items-center gap-2 rounded-xl bg-[#2563EB] px-4 text-sm font-semibold text-white hover:bg-[#1D4ED8]"
          >
            New Screening
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        }
      />

      <Card padding="md" className="space-y-4">
        {isStaff && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pb-3 border-b border-[#E2E8F0]">
            <Select
              label="Authorized Clinic"
              value={activeClinicId}
              onChange={(e) => {
                setSelectedClinicId(e.target.value);
                setOffset(0);
              }}
              options={staffMemberships.map((m) => ({
                value: m.clinic_id,
                label: `${m.clinic_name} (${formatRoleLabel(m.role)})`,
              }))}
            />
            <Select
              label="Enrolled Patient"
              value={selectedPatientId}
              onChange={(e) => {
                setSelectedPatientId(e.target.value);
                setOffset(0);
              }}
              options={
                clinicPatients.length > 0
                  ? clinicPatients.map((p) => ({
                      value: p.patient_id,
                      label: `${p.patient_ref} — ${p.display_name}`,
                    }))
                  : [{ value: "", label: "No enrolled patients" }]
              }
            />
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <Input
            label="Search Scan / File"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder="SCN-..., filename..."
            leftAddon={<Search className="h-4 w-4" aria-hidden="true" />}
          />
          <Select
            label="Processing Status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setOffset(0);
            }}
            options={[
              { value: "ALL", label: "All Statuses" },
              { value: "completed", label: "Completed" },
              { value: "partial", label: "Partial" },
              { value: "failed", label: "Failed" },
            ]}
          />
          <Input
            label="From Date"
            type="date"
            value={dateFrom}
            onChange={(e) => {
              setDateFrom(e.target.value);
              setOffset(0);
            }}
            leftAddon={<Calendar className="h-4 w-4" aria-hidden="true" />}
          />
          <Input
            label="To Date"
            type="date"
            value={dateTo}
            onChange={(e) => {
              setDateTo(e.target.value);
              setOffset(0);
            }}
            leftAddon={<Filter className="h-4 w-4" aria-hidden="true" />}
          />
        </div>
      </Card>

      {loading ? (
        <LoadingState
          title="Loading persisted scan records..."
          description="Fetching authorized scan history and timeline events."
        />
      ) : error ? (
        <ErrorState
          title="Unable to Load Scan History"
          description={error}
          action={
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setLoading(true);
                setReloadKey((k) => k + 1);
              }}
            >
              Retry
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-8 space-y-4">
            <DataTable
              columns={columns}
              data={filteredItems}
              rowKey={(item) => item.scan_id}
              emptyState={
                <EmptyState
                  title="No persisted scans found"
                  description="Upload a retinal scan on the Analyze workspace to create a persisted screening history record."
                  action={
                    <Link
                      href="/analyze"
                      className="inline-flex h-9 items-center rounded-xl bg-[#2563EB] px-4 text-xs font-semibold text-white hover:bg-[#1D4ED8]"
                    >
                      Analyze Retinal Image
                    </Link>
                  }
                />
              }
            />

            {total > 0 && (
              <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-[#475569]">
                <span>
                  Showing {offset + 1}–{Math.min(offset + PAGE_LIMIT, total)} of{" "}
                  <strong>{total}</strong> persisted scans
                </span>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!hasPrev}
                    onClick={() => setOffset(Math.max(0, offset - PAGE_LIMIT))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!hasNext}
                    onClick={() => setOffset(offset + PAGE_LIMIT)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            )}
          </div>

          {/* Patient Screening Timeline */}
          <Card padding="md" className="lg:col-span-4 space-y-4">
            <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
              <div className="flex items-center gap-2">
                <Clock className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
                <h2 className="text-base font-bold text-[#0F172A]">
                  Patient Scan Timeline
                </h2>
              </div>
              <Badge tone="neutral">
                {(historyData?.timeline ?? []).length} Events
              </Badge>
            </div>

            {!historyData || historyData.timeline.length === 0 ? (
              <p className="text-xs text-[#64748B]">
                No processing timeline events recorded yet.
              </p>
            ) : (
              <ol className="space-y-3 border-l-2 border-[#E2E8F0] pl-4 ml-1">
                {historyData.timeline.map((ev) => (
                  <li key={ev.event_id} className="relative text-xs">
                    <span className="font-mono text-[11px] font-bold text-[#2563EB] block">
                      {ev.scan_ref} • {ev.event_type}
                    </span>
                    <p className="text-[#0F172A] mt-0.5">{ev.detail || ev.status}</p>
                    <span className="text-[11px] text-[#64748B]">
                      {ev.occurred_at.slice(0, 19).replace("T", " ")}
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
