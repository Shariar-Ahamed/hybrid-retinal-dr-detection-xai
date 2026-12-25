"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  CheckCircle2,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { formatRoleLabel, useOptionalAuth } from "@/components/auth/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { Input } from "@/components/ui/Input";
import { LoadingState } from "@/components/ui/LoadingState";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { ApiClientError } from "@/lib/api/client";
import {
  fetchClinicPatientDetail,
  recordClinicianMedicalHistory,
} from "@/lib/api/patients";
import type { ClinicPatientDetailResponse, DiabetesType } from "@/lib/api/types";

function splitList(raw: string): string[] {
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export default function ClinicPatientDetailPage() {
  const params = useParams<{ clinicId: string; patientId: string }>();
  const clinicId = params?.clinicId ?? "";
  const patientId = params?.patientId ?? "";
  const auth = useOptionalAuth();

  const [detail, setDetail] = useState<ClinicPatientDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Ophthalmologist verified history form
  const [diabetesType, setDiabetesType] = useState("type_2");
  const [durationYears, setDurationYears] = useState("");
  const [diagnoses, setDiagnoses] = useState("");
  const [medications, setMedications] = useState("");
  const [clinicalNotes, setClinicalNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState<string | null>(null);

  const loadDetail = useCallback(
    async (signal?: AbortSignal) => {
      if (!clinicId || !patientId) return;
      setLoading(true);
      setError(null);
      try {
        const res = await fetchClinicPatientDetail(clinicId, patientId, signal);
        setDetail(res);
      } catch (err) {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setError(
          err instanceof Error
            ? err.message
            : "Unable to load clinic patient record."
        );
      } finally {
        setLoading(false);
      }
    },
    [clinicId, patientId]
  );

  useEffect(() => {
    if (!clinicId || !patientId) return;
    const controller = new AbortController();
    fetchClinicPatientDetail(clinicId, patientId, controller.signal)
      .then((res) => {
        setDetail(res);
        setError(null);
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setError(
          err instanceof Error
            ? err.message
            : "Unable to load clinic patient record."
        );
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [clinicId, patientId]);

  const handleRecordVerified = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();
    if (saving || !clinicId || !patientId) return;
    setSaveError(null);
    setSaveSuccess(null);

    const parsedDuration = durationYears.trim() ? Number(durationYears) : null;
    if (
      parsedDuration !== null &&
      (Number.isNaN(parsedDuration) || parsedDuration < 0 || parsedDuration > 120)
    ) {
      setSaveError("Diabetes duration must be between 0 and 120 years.");
      return;
    }

    setSaving(true);
    try {
      await recordClinicianMedicalHistory(
        clinicId,
        patientId,
        {
          diabetes_type: (diabetesType || null) as DiabetesType | null,
          diabetes_duration_years: parsedDuration,
          existing_diagnoses: splitList(diagnoses),
          current_medications: splitList(medications),
          clinical_notes: clinicalNotes.trim() || null,
        },
        auth?.csrfToken
      );
      setDiagnoses("");
      setMedications("");
      setClinicalNotes("");
      setDurationYears("");
      setSaveSuccess("Clinician-verified medical history recorded.");
      await loadDetail();
    } catch (err) {
      setSaveError(
        err instanceof Error
          ? err.message
          : "Unable to record verified medical history."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link
          href="/patients"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#475569] hover:text-[#2563EB]"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to Clinic Directory
        </Link>
      </div>

      {loading ? (
        <LoadingState
          title="Verifying clinic access..."
          description="Loading clinic-scoped patient record."
        />
      ) : error || !detail ? (
        <ErrorState
          title="Clinic Patient Access Denied or Unavailable"
          description={error || "Patient record unavailable."}
          action={
            <Button variant="outline" size="sm" onClick={() => void loadDetail()}>
              Retry
            </Button>
          }
        />
      ) : (
        <>
          <PageHeader
            title={`${detail.profile.display_name} (${detail.profile.patient_ref})`}
            description={`${detail.clinic_name} • Scoped Access: ${formatRoleLabel(detail.caller_role)}`}
            badgeText={formatRoleLabel(detail.caller_role)}
          />

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <Card padding="md" className="lg:col-span-5 space-y-3">
              <h2 className="text-base font-bold text-[#0F172A] border-b border-[#E2E8F0] pb-2.5">
                Patient Demographics (Clinic Scoped)
              </h2>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div>
                  <span className="text-[#64748B] block">Patient Ref</span>
                  <span className="font-mono font-bold text-[#2563EB]">
                    {detail.profile.patient_ref}
                  </span>
                </div>
                <div>
                  <span className="text-[#64748B] block">Sex</span>
                  <span className="font-semibold text-[#0F172A]">
                    {detail.profile.sex || "Not specified"}
                  </span>
                </div>
                <div>
                  <span className="text-[#64748B] block">Date of Birth</span>
                  <span className="font-semibold text-[#0F172A]">
                    {detail.profile.date_of_birth || "Not specified"}
                  </span>
                </div>
                <div>
                  <span className="text-[#64748B] block">Contact Phone</span>
                  <span className="font-semibold text-[#0F172A]">
                    {detail.profile.contact_phone || "Not provided"}
                  </span>
                </div>
              </div>
            </Card>

            <Card padding="md" className="lg:col-span-7 space-y-3">
              <h2 className="text-base font-bold text-[#0F172A] border-b border-[#E2E8F0] pb-2.5">
                Active Consent Statuses
              </h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {detail.consents.effective_statuses.map((c) => (
                  <div
                    key={c.consent_type}
                    className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2.5 flex items-center justify-between text-xs"
                  >
                    <span className="font-semibold text-[#0F172A]">
                      {c.consent_type}
                    </span>
                    <Badge tone={c.is_granted_active ? "success" : "neutral"}>
                      {c.is_granted_active ? "Granted" : "Not Granted"}
                    </Badge>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          {!detail.medical_history_access_granted ? (
            <Card padding="md" className="border-[#FDE68A] bg-[#FFFBEB]/60">
              <div className="flex items-start gap-3 text-xs text-[#92400E]">
                <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
                <div>
                  <p className="font-bold">
                    Medical History Restricted to Ophthalmologists
                  </p>
                  <p className="mt-0.5">
                    Per blueprint privacy rules, Clinic Admins manage clinic
                    associations and consent status while granular clinical
                    medical histories remain restricted to Ophthalmologists.
                  </p>
                </div>
              </div>
            </Card>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              <Card padding="md" className="lg:col-span-7 space-y-4">
                <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
                  <div className="flex items-center gap-2">
                    <ShieldCheck
                      className="h-4 w-4 text-[#059669]"
                      aria-hidden="true"
                    />
                    <h2 className="text-base font-bold text-[#0F172A]">
                      Medical History (Patient-Reported vs Clinician-Verified)
                    </h2>
                  </div>
                </div>

                {detail.medical_histories.length === 0 ? (
                  <EmptyState
                    title="No medical history recorded yet"
                    description="No self-reported or verified history records exist for this patient."
                  />
                ) : (
                  <div className="space-y-3">
                    {detail.medical_histories.map((entry) => (
                      <div
                        key={entry.id}
                        className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 text-xs space-y-1.5"
                      >
                        <div className="flex items-center justify-between">
                          <Badge
                            tone={
                              entry.entry_source === "clinician_verified"
                                ? "success"
                                : "warning"
                            }
                          >
                            {entry.entry_source === "clinician_verified"
                              ? "Clinician Verified"
                              : "Patient Reported"}
                          </Badge>
                          <span className="text-[#64748B]">
                            {entry.created_at.slice(0, 10)}
                          </span>
                        </div>
                        <p className="text-[#0F172A]">
                          <strong>Diabetes:</strong>{" "}
                          {entry.diabetes_type || "Unspecified"}{" "}
                          {entry.diabetes_duration_years !== null
                            ? `(${entry.diabetes_duration_years} yrs)`
                            : ""}
                        </p>
                        {entry.existing_diagnoses.length > 0 && (
                          <p className="text-[#334155]">
                            <strong>Diagnoses:</strong>{" "}
                            {entry.existing_diagnoses.join(", ")}
                          </p>
                        )}
                        {entry.current_medications.length > 0 && (
                          <p className="text-[#334155]">
                            <strong>Medications:</strong>{" "}
                            {entry.current_medications.join(", ")}
                          </p>
                        )}
                        {entry.clinical_notes && (
                          <p className="text-[#475569]">{entry.clinical_notes}</p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </Card>

              <Card padding="md" className="lg:col-span-5 space-y-4">
                <h2 className="text-base font-bold text-[#0F172A] border-b border-[#E2E8F0] pb-2.5">
                  Record Clinician-Verified Entry
                </h2>
                <form onSubmit={handleRecordVerified} className="space-y-3">
                  {saveError && (
                    <div
                      role="alert"
                      className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs font-semibold text-[#B91C1C]"
                    >
                      {saveError}
                    </div>
                  )}
                  {saveSuccess && (
                    <div
                      role="status"
                      className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] px-3 py-2 text-xs font-semibold text-[#065F46] flex items-center gap-2"
                    >
                      <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                      {saveSuccess}
                    </div>
                  )}

                  <div className="grid grid-cols-2 gap-3">
                    <Select
                      label="Diabetes Type"
                      value={diabetesType}
                      onChange={(e) => setDiabetesType(e.target.value)}
                      options={[
                        { value: "type_2", label: "Type 2" },
                        { value: "type_1", label: "Type 1" },
                        { value: "gestational", label: "Gestational" },
                        { value: "none", label: "None" },
                        { value: "other", label: "Other" },
                      ]}
                    />
                    <Input
                      label="Duration (Years)"
                      type="number"
                      step="0.5"
                      value={durationYears}
                      onChange={(e) => setDurationYears(e.target.value)}
                    />
                  </div>
                  <Input
                    label="Verified Diagnoses (comma-separated)"
                    value={diagnoses}
                    onChange={(e) => setDiagnoses(e.target.value)}
                  />
                  <Input
                    label="Medications (comma-separated)"
                    value={medications}
                    onChange={(e) => setMedications(e.target.value)}
                  />
                  <div>
                    <label
                      htmlFor="verifiedNotes"
                      className="block text-xs font-semibold text-[#334155] mb-1.5"
                    >
                      Clinical Verification Notes
                    </label>
                    <textarea
                      id="verifiedNotes"
                      rows={3}
                      value={clinicalNotes}
                      onChange={(e) => setClinicalNotes(e.target.value)}
                      className="w-full rounded-xl border border-[#E2E8F0] bg-white p-2.5 text-sm text-[#0F172A]"
                    />
                  </div>
                  <Button
                    type="submit"
                    variant="primary"
                    size="md"
                    fullWidth
                    disabled={saving}
                  >
                    {saving ? "Recording..." : "Save Verified History"}
                  </Button>
                </form>
              </Card>
            </div>
          )}
        </>
      )}
    </div>
  );
}
