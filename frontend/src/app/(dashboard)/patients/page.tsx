"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Building2,
  Eye,
  FileCheck2,
  FileHeart,
  Plus,
  Search,
  ShieldAlert,
  User,
} from "lucide-react";
import { formatRoleLabel, useOptionalAuth } from "@/components/auth/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { DataTable, type DataTableColumn } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { Input } from "@/components/ui/Input";
import { LoadingState } from "@/components/ui/LoadingState";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { ApiClientError } from "@/lib/api/client";
import {
  enrollClinicPatient,
  fetchClinicPatients,
  fetchMyPatientProfile,
} from "@/lib/api/patients";
import type {
  ClinicPatientDirectoryItem,
  ClinicPatientDirectoryResponse,
  PatientProfileResponse,
} from "@/lib/api/types";

const STAFF_DIRECTORY_ROLES = new Set([
  "clinic_admin",
  "ophthalmologist",
  "technician",
]);

export default function PatientsPage() {
  const auth = useOptionalAuth();
  const user = auth?.user ?? null;

  const staffMemberships = useMemo(
    () =>
      (user?.clinic_memberships ?? []).filter(
        (m) =>
          m.membership_status === "active" && STAFF_DIRECTORY_ROLES.has(m.role)
      ),
    [user]
  );

  const isPatientUser = Boolean(
    user &&
      (user.system_role === "patient" ||
        user.roles.includes("patient"))
  );

  const isResearcherOnly = Boolean(
    user &&
      staffMemberships.length === 0 &&
      !isPatientUser &&
      user.roles.includes("researcher")
  );

  const [selectedClinicId, setSelectedClinicId] = useState<string>("");
  const activeClinicId =
    selectedClinicId || staffMemberships[0]?.clinic_id || "";
  const activeMembership =
    staffMemberships.find((m) => m.clinic_id === activeClinicId) ?? null;

  // Clinic Directory State
  const [directory, setDirectory] =
    useState<ClinicPatientDirectoryResponse | null>(null);
  const [dirLoading, setDirLoading] = useState(false);
  const [dirError, setDirError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [consentFilter, setConsentFilter] = useState("ALL");

  // Enroll Modal State (Clinic Admin only)
  const [enrollOpen, setEnrollOpen] = useState(false);
  const [enrollPatientRef, setEnrollPatientRef] = useState("");
  const [enrollNotes, setEnrollNotes] = useState("");
  const [enrollSubmitting, setEnrollSubmitting] = useState(false);
  const [enrollError, setEnrollError] = useState<string | null>(null);

  // Patient Self-Service State
  const [myProfile, setMyProfile] = useState<PatientProfileResponse | null>(
    null
  );
  const [myProfileMissing, setMyProfileMissing] = useState(false);
  const [myLoading, setMyLoading] = useState(false);
  const [myError, setMyError] = useState<string | null>(null);

  const loadClinicDirectory = useCallback(
    async (clinicId: string, signal?: AbortSignal) => {
      if (!clinicId) return;
      setDirLoading(true);
      setDirError(null);
      try {
        const res = await fetchClinicPatients(clinicId, signal);
        setDirectory(res);
      } catch (err) {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setDirectory(null);
        setDirError(
          err instanceof Error
            ? err.message
            : "Unable to load clinic patient directory."
        );
      } finally {
        setDirLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    if (!activeClinicId) return;
    const controller = new AbortController();
    fetchClinicPatients(activeClinicId, controller.signal)
      .then((res) => {
        setDirectory(res);
        setDirError(null);
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setDirectory(null);
        setDirError(
          err instanceof Error
            ? err.message
            : "Unable to load clinic patient directory."
        );
      })
      .finally(() => setDirLoading(false));
    return () => controller.abort();
  }, [activeClinicId]);

  useEffect(() => {
    if (staffMemberships.length > 0 || !isPatientUser) return;
    const controller = new AbortController();
    fetchMyPatientProfile(controller.signal)
      .then((res) => {
        setMyProfile(res);
        setMyProfileMissing(false);
        setMyError(null);
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        if (err instanceof ApiClientError && err.status === 404) {
          setMyProfile(null);
          setMyProfileMissing(true);
          return;
        }
        setMyError(
          err instanceof Error ? err.message : "Unable to load patient profile."
        );
      })
      .finally(() => setMyLoading(false));

    return () => controller.abort();
  }, [staffMemberships.length, isPatientUser]);

  const filteredDirectoryRows = useMemo(() => {
    const rows = directory?.patients ?? [];
    const q = search.trim().toLowerCase();
    return rows.filter((row) => {
      const matchesQuery =
        !q ||
        row.display_name.toLowerCase().includes(q) ||
        row.patient_ref.toLowerCase().includes(q);
      const matchesConsent =
        consentFilter === "ALL" ||
        (consentFilter === "AI_GRANTED" && row.ai_screening_consent_granted) ||
        (consentFilter === "AI_MISSING" && !row.ai_screening_consent_granted);
      return matchesQuery && matchesConsent;
    });
  }, [directory, search, consentFilter]);

  const handleEnrollSubmit = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();
    if (!activeClinicId || enrollSubmitting) return;
    const refCleaned = enrollPatientRef.trim().toUpperCase();
    if (!refCleaned) {
      setEnrollError("Enter a valid Patient Reference ID (e.g. PT-A1B2C3D4).");
      return;
    }

    setEnrollSubmitting(true);
    setEnrollError(null);
    try {
      await enrollClinicPatient(
        activeClinicId,
        {
          patient_ref: refCleaned,
          notes: enrollNotes.trim() || undefined,
        },
        auth?.csrfToken
      );
      setEnrollOpen(false);
      setEnrollPatientRef("");
      setEnrollNotes("");
      await loadClinicDirectory(activeClinicId);
    } catch (err) {
      setEnrollError(
        err instanceof Error ? err.message : "Failed to enroll patient."
      );
    } finally {
      setEnrollSubmitting(false);
    }
  };

  if (auth?.status === "loading") {
    return (
      <LoadingState
        title="Loading authorized patient workspace..."
        description="Verifying session roles and clinic scope."
      />
    );
  }

  // Case 1: Authorized Clinic Staff View (Clinic Admin, Ophthalmologist, Technician)
  if (staffMemberships.length > 0 && activeMembership) {
    const canViewDetails =
      activeMembership.role === "clinic_admin" ||
      activeMembership.role === "ophthalmologist";
    const canEnroll = activeMembership.role === "clinic_admin";
    const isTechnician = activeMembership.role === "technician";

    const columns: DataTableColumn<ClinicPatientDirectoryItem>[] = [
      {
        key: "ref",
        header: "Patient Ref",
        render: (row) => (
          <span className="font-mono text-xs font-bold text-[#2563EB]">
            {row.patient_ref}
          </span>
        ),
      },
      {
        key: "name",
        header: "Patient",
        render: (row) => (
          <div>
            <p className="font-semibold text-[#0F172A]">{row.display_name}</p>
            {!isTechnician && (row.date_of_birth || row.sex) && (
              <p className="text-xs text-[#64748B]">
                {[row.date_of_birth, row.sex].filter(Boolean).join(" • ")}
              </p>
            )}
          </div>
        ),
      },
      {
        key: "status",
        header: "Clinic Enrollment",
        render: (row) => (
          <Badge tone={row.association_status === "active" ? "success" : "neutral"}>
            {row.association_status}
          </Badge>
        ),
      },
      {
        key: "ai_consent",
        header: "AI Screening Consent",
        render: (row) => (
          <Badge tone={row.ai_screening_consent_granted ? "success" : "warning"}>
            {row.ai_screening_consent_granted ? "Granted" : "Not Granted"}
          </Badge>
        ),
      },
      {
        key: "action",
        header: "Record",
        render: (row) =>
          canViewDetails ? (
            <Link
              href={`/patients/clinic/${activeClinicId}/${row.patient_id}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#0F172A] hover:border-[#2563EB] hover:text-[#2563EB]"
            >
              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
              Open
            </Link>
          ) : (
            <span className="text-xs text-[#64748B]">Intake Lookup Only</span>
          ),
      },
    ];

    return (
      <div className="space-y-6">
        <PageHeader
          title="Clinic Patient Directory"
          description={`Authorized clinic-scoped records for ${activeMembership.clinic_name}.`}
          badgeText={formatRoleLabel(activeMembership.role)}
          actions={
            canEnroll ? (
              <Button
                variant="primary"
                size="md"
                onClick={() => {
                  setEnrollError(null);
                  setEnrollOpen(true);
                }}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                Enroll Patient
              </Button>
            ) : undefined
          }
        />

        {isTechnician && (
          <div
            role="note"
            className="rounded-2xl border border-[#BFDBFE] bg-[#EFF6FF] px-4 py-3 text-xs text-[#1E3A8A]"
          >
            <strong>Technician Privacy Scope:</strong> Only patient reference
            identifiers, display names, and screening consent status are shown
            for intake verification. Granular medical histories remain restricted.
          </div>
        )}

        <Card padding="md" className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 items-end">
            <Select
              label="Authorized Clinic"
              value={activeClinicId}
              onChange={(e) => setSelectedClinicId(e.target.value)}
              options={staffMemberships.map((m) => ({
                value: m.clinic_id,
                label: `${m.clinic_name} (${formatRoleLabel(m.role)})`,
              }))}
            />
            <Input
              label="Search Clinic Directory"
              placeholder="Search by patient name or PT reference..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              leftAddon={<Search className="h-4 w-4" aria-hidden="true" />}
            />
            <Select
              label="Screening Consent Filter"
              value={consentFilter}
              onChange={(e) => setConsentFilter(e.target.value)}
              options={[
                { value: "ALL", label: "All Enrolled Patients" },
                { value: "AI_GRANTED", label: "AI Screening Consent Granted" },
                { value: "AI_MISSING", label: "AI Screening Consent Not Granted" },
              ]}
            />
          </div>
        </Card>

        {dirLoading ? (
          <LoadingState
            title="Loading enrolled clinic patients..."
            description="Fetching clinic-scoped records."
          />
        ) : dirError ? (
          <ErrorState
            title="Unable to Load Clinic Directory"
            description={dirError}
            action={
              <Button
                variant="outline"
                size="sm"
                onClick={() => void loadClinicDirectory(activeClinicId)}
              >
                Retry
              </Button>
            }
          />
        ) : (
          <DataTable
            columns={columns}
            data={filteredDirectoryRows}
            rowKey={(r) => r.patient_id}
            emptyState={
              <EmptyState
                title="No enrolled patients in this clinic"
                description="Patients explicitly associated with this clinic will appear here."
              />
            }
          />
        )}

        <Modal
          open={enrollOpen}
          onClose={() => setEnrollOpen(false)}
          title="Enroll Existing Patient Into Clinic"
          subtitle={`Clinic: ${activeMembership.clinic_name}`}
        >
          <form onSubmit={handleEnrollSubmit} className="space-y-4">
            {enrollError && (
              <div
                role="alert"
                className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs font-semibold text-[#B91C1C]"
              >
                {enrollError}
              </div>
            )}
            <Input
              label="Patient Reference ID"
              placeholder="e.g. PT-1A2B3C4D"
              value={enrollPatientRef}
              onChange={(e) => setEnrollPatientRef(e.target.value)}
            />
            <Input
              label="Enrollment Note (Optional)"
              placeholder="e.g. Referred for baseline DR screening"
              value={enrollNotes}
              onChange={(e) => setEnrollNotes(e.target.value)}
            />
            <div className="flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setEnrollOpen(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                variant="primary"
                size="sm"
                disabled={enrollSubmitting}
              >
                {enrollSubmitting ? "Enrolling..." : "Confirm Enrollment"}
              </Button>
            </div>
          </form>
        </Modal>
      </div>
    );
  }

  // Case 2: Researcher / Unprivileged Global Role Access Restriction
  if (isResearcherOnly || (user && !isPatientUser)) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Patient Management"
          description="Role-restricted healthcare privacy protection."
          badgeText={
            user?.roles?.[0] ? formatRoleLabel(user.roles[0]) : "Restricted"
          }
        />
        <Card padding="lg" className="border-[#FECACA] bg-[#FEF2F2]/60 space-y-3">
          <div className="flex items-start gap-3">
            <ShieldAlert
              className="h-5 w-5 text-[#B91C1C] shrink-0 mt-0.5"
              aria-hidden="true"
            />
            <div>
              <h2 className="text-base font-bold text-[#0F172A]">
                Identifiable Patient Access Restricted
              </h2>
              <p className="mt-1 text-sm text-[#475569] leading-relaxed">
                Your current role does not hold direct authorization to browse
                identifiable patient directories or medical histories. Researcher
                access requires de-identified cohort workflows in a future phase,
                and Super Admin accounts do not receive implicit clinical chart
                access without explicit clinic membership.
              </p>
            </div>
          </div>
        </Card>
      </div>
    );
  }

  // Case 3: Patient Self-Service Portal
  return (
    <div className="space-y-6">
      <PageHeader
        title="Patient Profile & Privacy Portal"
        description="Manage your own demographic details, patient-reported medical history, clinic enrollments, and versioned consents."
        badgeText="Patient Self-Service"
      />

      {myLoading ? (
        <LoadingState
          title="Loading your patient profile..."
          description="Fetching your demographic details."
        />
      ) : myError ? (
        <ErrorState title="Unable to Load Profile" description={myError} />
      ) : (
        <Card padding="md" className="space-y-4">
          {myProfileMissing || !myProfile ? (
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
              <div>
                <h2 className="text-base font-bold text-[#0F172A]">
                  Complete Your Patient Profile
                </h2>
                <p className="mt-1 text-sm text-[#475569]">
                  Create your unique patient reference profile before granting
                  screening consents or associating with a clinic.
                </p>
              </div>
              <Link
                href="/patients/me"
                className="inline-flex h-10 items-center justify-center gap-2 rounded-xl bg-[#2563EB] px-4 text-sm font-semibold text-white hover:bg-[#1D4ED8] shrink-0"
              >
                Create Patient Profile
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          ) : (
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-bold text-[#0F172A]">
                    {myProfile.display_name}
                  </h2>
                  <Badge tone="primary">{myProfile.patient_ref}</Badge>
                </div>
                <p className="mt-1 text-xs text-[#475569]">
                  Enrolled clinics:{" "}
                  {myProfile.clinic_associations.length > 0
                    ? myProfile.clinic_associations
                        .map((a) => `${a.clinic_name} (${a.association_status})`)
                        .join(", ")
                    : "None yet"}
                </p>
              </div>
              <Badge tone="success">Active Profile</Badge>
            </div>
          )}
        </Card>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card padding="md" className="space-y-3">
          <User className="h-5 w-5 text-[#2563EB]" aria-hidden="true" />
          <h3 className="text-sm font-bold text-[#0F172A]">My Profile</h3>
          <p className="text-xs text-[#475569]">
            Update preferred display name, contact phone, and clinic associations.
          </p>
          <Link
            href="/patients/me"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#2563EB] hover:underline"
          >
            Open Profile <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </Card>

        <Card padding="md" className="space-y-3">
          <FileHeart className="h-5 w-5 text-[#2563EB]" aria-hidden="true" />
          <h3 className="text-sm font-bold text-[#0F172A]">Medical History</h3>
          <p className="text-xs text-[#475569]">
            Review clinician-verified notes and manage your patient-reported
            diabetes history.
          </p>
          <Link
            href="/patients/me/medical-history"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#2563EB] hover:underline"
          >
            Open Medical History{" "}
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </Card>

        <Card padding="md" className="space-y-3">
          <FileCheck2 className="h-5 w-5 text-[#2563EB]" aria-hidden="true" />
          <h3 className="text-sm font-bold text-[#0F172A]">Consent Controls</h3>
          <p className="text-xs text-[#475569]">
            Grant or withdraw granular permissions for AI screening, data storage,
            clinic sharing, or de-identified research.
          </p>
          <Link
            href="/patients/me/consents"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#2563EB] hover:underline"
          >
            Manage Consents{" "}
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </Card>
      </div>

      {myProfile && myProfile.clinic_associations.length > 0 && (
        <Card padding="md" className="space-y-3">
          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-sm font-bold text-[#0F172A]">
              Clinic Associations
            </h2>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {myProfile.clinic_associations.map((assoc) => (
              <div
                key={assoc.association_id}
                className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs flex items-center justify-between"
              >
                <div>
                  <p className="font-bold text-[#0F172A]">{assoc.clinic_name}</p>
                  <p className="text-[#475569]">
                    Enrolled: {assoc.enrolled_at.slice(0, 10)}
                  </p>
                </div>
                <Badge
                  tone={assoc.association_status === "active" ? "success" : "neutral"}
                >
                  {assoc.association_status}
                </Badge>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
