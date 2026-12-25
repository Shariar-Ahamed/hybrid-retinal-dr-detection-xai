"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, FileHeart, ShieldCheck } from "lucide-react";
import { useOptionalAuth } from "@/components/auth/AuthProvider";
import { PatientPortalNav } from "@/components/patients/PatientPortalNav";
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
  createMyMedicalHistory,
  fetchMyMedicalHistory,
  updateMyMedicalHistory,
} from "@/lib/api/patients";
import type { DiabetesType, MedicalHistoryResponse } from "@/lib/api/types";

function splitCommaList(raw: string): string[] {
  return raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export default function MyMedicalHistoryPage() {
  const auth = useOptionalAuth();
  const [entries, setEntries] = useState<MedicalHistoryResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [editingEntryId, setEditingEntryId] = useState<string | null>(null);
  const [diabetesType, setDiabetesType] = useState<string>("type_2");
  const [durationYears, setDurationYears] = useState<string>("");
  const [diagnoses, setDiagnoses] = useState("");
  const [conditions, setConditions] = useState("");
  const [familyHistory, setFamilyHistory] = useState("");
  const [medications, setMedications] = useState("");
  const [allergies, setAllergies] = useState("");
  const [notes, setNotes] = useState("");

  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [formSuccess, setFormSuccess] = useState<string | null>(null);

  const loadHistory = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const list = await fetchMyMedicalHistory(signal);
      setEntries(list);
    } catch (err) {
      if (err instanceof ApiClientError && err.code === "request_cancelled") {
        return;
      }
      setError(
        err instanceof Error ? err.message : "Unable to load medical history."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchMyMedicalHistory(controller.signal)
      .then((list) => {
        setEntries(list);
        setError(null);
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setError(
          err instanceof Error ? err.message : "Unable to load medical history."
        );
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, []);

  const startEditingReported = (item: MedicalHistoryResponse) => {
    setEditingEntryId(item.id);
    setDiabetesType(item.diabetes_type ?? "");
    setDurationYears(
      item.diabetes_duration_years !== null
        ? String(item.diabetes_duration_years)
        : ""
    );
    setDiagnoses(item.existing_diagnoses.join(", "));
    setConditions(item.medical_conditions.join(", "));
    setFamilyHistory(item.family_history.join(", "));
    setMedications(item.current_medications.join(", "));
    setAllergies(item.allergies.join(", "));
    setNotes(item.clinical_notes ?? "");
    setFormError(null);
    setFormSuccess(null);
  };

  const resetForm = () => {
    setEditingEntryId(null);
    setDiabetesType("type_2");
    setDurationYears("");
    setDiagnoses("");
    setConditions("");
    setFamilyHistory("");
    setMedications("");
    setAllergies("");
    setNotes("");
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (saving) return;
    setFormError(null);
    setFormSuccess(null);

    const parsedDuration = durationYears.trim() ? Number(durationYears) : null;
    if (
      parsedDuration !== null &&
      (Number.isNaN(parsedDuration) || parsedDuration < 0 || parsedDuration > 120)
    ) {
      setFormError("Diabetes duration must be between 0 and 120 years.");
      return;
    }

    const payload = {
      diabetes_type: (diabetesType || null) as DiabetesType | null,
      diabetes_duration_years: parsedDuration,
      existing_diagnoses: splitCommaList(diagnoses),
      medical_conditions: splitCommaList(conditions),
      family_history: splitCommaList(familyHistory),
      current_medications: splitCommaList(medications),
      allergies: splitCommaList(allergies),
      clinical_notes: notes.trim() || null,
    };

    setSaving(true);
    try {
      if (editingEntryId) {
        await updateMyMedicalHistory(editingEntryId, payload, auth?.csrfToken);
        setFormSuccess("Patient-reported history entry updated.");
      } else {
        await createMyMedicalHistory(payload, auth?.csrfToken);
        setFormSuccess("Patient-reported history entry recorded.");
      }
      resetForm();
      await loadHistory();
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Unable to save medical history."
      );
    } finally {
      setSaving(false);
    }
  };

  const clinicianEntries = entries.filter(
    (e) => e.entry_source === "clinician_verified"
  );
  const patientEntries = entries.filter(
    (e) => e.entry_source === "patient_reported"
  );

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link
          href="/patients"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#475569] hover:text-[#2563EB]"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to Patient Hub
        </Link>
      </div>

      <PageHeader
        title="Medical History"
        description="Patient-reported diabetes and medication details are strictly separated from clinician-verified clinical entries."
        badgeText="Attributed Records"
      />

      <PatientPortalNav />

      {loading ? (
        <LoadingState
          title="Loading your medical history..."
          description="Fetching attributed clinical and self-reported entries."
        />
      ) : error ? (
        <ErrorState
          title="Unable to Load Medical History"
          description={error}
          action={
            <Button variant="outline" size="sm" onClick={() => void loadHistory()}>
              Retry
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-7 space-y-6">
            {/* Clinician-Verified Section */}
            <Card padding="md" className="space-y-4">
              <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
                <div className="flex items-center gap-2">
                  <ShieldCheck
                    className="h-4 w-4 text-[#059669]"
                    aria-hidden="true"
                  />
                  <h2 className="text-base font-bold text-[#0F172A]">
                    Clinician-Verified Records
                  </h2>
                </div>
                <Badge tone="success">Read-Only Verified</Badge>
              </div>

              {clinicianEntries.length === 0 ? (
                <EmptyState
                  title="No clinician-verified history yet"
                  description="An Ophthalmologist in your associated clinic can add verified clinical history entries."
                />
              ) : (
                <div className="space-y-3">
                  {clinicianEntries.map((item) => (
                    <div
                      key={item.id}
                      className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5]/40 p-4 text-xs space-y-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <Badge tone="success">Clinician Verified</Badge>
                        <span className="text-[#475569]">
                          Verified:{" "}
                          {(item.verified_at || item.created_at).slice(0, 10)}
                        </span>
                      </div>
                      <p className="text-[#0F172A]">
                        <strong>Diabetes:</strong>{" "}
                        {item.diabetes_type || "Unspecified"}{" "}
                        {item.diabetes_duration_years !== null
                          ? `(${item.diabetes_duration_years} yrs)`
                          : ""}
                      </p>
                      {item.existing_diagnoses.length > 0 && (
                        <p className="text-[#334155]">
                          <strong>Diagnoses:</strong>{" "}
                          {item.existing_diagnoses.join(", ")}
                        </p>
                      )}
                      {item.current_medications.length > 0 && (
                        <p className="text-[#334155]">
                          <strong>Medications:</strong>{" "}
                          {item.current_medications.join(", ")}
                        </p>
                      )}
                      {item.clinical_notes && (
                        <p className="text-[#475569]">{item.clinical_notes}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </Card>

            {/* Patient-Reported Section */}
            <Card padding="md" className="space-y-4">
              <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
                <div className="flex items-center gap-2">
                  <FileHeart
                    className="h-4 w-4 text-[#2563EB]"
                    aria-hidden="true"
                  />
                  <h2 className="text-base font-bold text-[#0F172A]">
                    Patient-Reported Entries
                  </h2>
                </div>
                <Badge tone="warning">Self-Reported</Badge>
              </div>

              {patientEntries.length === 0 ? (
                <EmptyState
                  title="No self-reported entries yet"
                  description="Use the form on the right to record your diabetes history, medications, or allergies."
                />
              ) : (
                <div className="space-y-3">
                  {patientEntries.map((item) => (
                    <div
                      key={item.id}
                      className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-xs space-y-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <Badge tone="warning">Patient Reported</Badge>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => startEditingReported(item)}
                        >
                          Edit
                        </Button>
                      </div>
                      <p className="text-[#0F172A]">
                        <strong>Diabetes:</strong>{" "}
                        {item.diabetes_type || "Unspecified"}{" "}
                        {item.diabetes_duration_years !== null
                          ? `(${item.diabetes_duration_years} yrs)`
                          : ""}
                      </p>
                      {item.current_medications.length > 0 && (
                        <p className="text-[#334155]">
                          <strong>Medications (self-reported):</strong>{" "}
                          {item.current_medications.join(", ")}
                        </p>
                      )}
                      {item.allergies.length > 0 && (
                        <p className="text-[#334155]">
                          <strong>Allergies:</strong> {item.allergies.join(", ")}
                        </p>
                      )}
                      {item.clinical_notes && (
                        <p className="text-[#475569]">{item.clinical_notes}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>

          <Card padding="md" className="lg:col-span-5">
            <h2 className="text-base font-bold text-[#0F172A] pb-3 mb-4 border-b border-[#E2E8F0]">
              {editingEntryId
                ? "Update Self-Reported History"
                : "Add Self-Reported History"}
            </h2>
            <form onSubmit={handleSubmit} className="space-y-3.5">
              {formError && (
                <div
                  role="alert"
                  className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs font-semibold text-[#B91C1C]"
                >
                  {formError}
                </div>
              )}
              {formSuccess && (
                <div
                  role="status"
                  className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] px-3 py-2 text-xs font-semibold text-[#065F46] flex items-center gap-2"
                >
                  <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {formSuccess}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Select
                  label="Diabetes History"
                  value={diabetesType}
                  onChange={(e) => setDiabetesType(e.target.value)}
                  options={[
                    { value: "type_2", label: "Type 2 Diabetes" },
                    { value: "type_1", label: "Type 1 Diabetes" },
                    { value: "gestational", label: "Gestational" },
                    { value: "none", label: "None" },
                    { value: "other", label: "Other" },
                    { value: "unknown", label: "Unknown" },
                  ]}
                />
                <Input
                  label="Duration (Years)"
                  type="number"
                  step="0.5"
                  value={durationYears}
                  onChange={(e) => setDurationYears(e.target.value)}
                  placeholder="e.g. 8"
                />
              </div>

              <Input
                label="Existing Diagnoses (comma-separated)"
                value={diagnoses}
                onChange={(e) => setDiagnoses(e.target.value)}
                placeholder="Hypertension, Dyslipidemia"
              />
              <Input
                label="Medical Conditions (comma-separated)"
                value={conditions}
                onChange={(e) => setConditions(e.target.value)}
                placeholder="Neuropathy"
              />
              <Input
                label="Family History (comma-separated)"
                value={familyHistory}
                onChange={(e) => setFamilyHistory(e.target.value)}
                placeholder="Type 2 DM (Mother)"
              />
              <Input
                label="Current Medications (Patient-Reported)"
                value={medications}
                onChange={(e) => setMedications(e.target.value)}
                placeholder="Metformin 500mg, Lisinopril"
              />
              <Input
                label="Allergies (comma-separated)"
                value={allergies}
                onChange={(e) => setAllergies(e.target.value)}
                placeholder="Penicillin"
              />

              <div>
                <label
                  htmlFor="patientHistoryNotes"
                  className="block text-xs font-semibold text-[#334155] mb-1.5"
                >
                  Additional Notes
                </label>
                <textarea
                  id="patientHistoryNotes"
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="w-full rounded-xl border border-[#E2E8F0] bg-white p-2.5 text-sm text-[#0F172A]"
                  placeholder="Symptoms or context you want your ophthalmologist to review..."
                />
              </div>

              <div className="flex gap-2">
                <Button type="submit" variant="primary" size="md" fullWidth disabled={saving}>
                  {saving
                    ? "Saving..."
                    : editingEntryId
                      ? "Save Update"
                      : "Submit Reported History"}
                </Button>
                {editingEntryId && (
                  <Button
                    type="button"
                    variant="outline"
                    size="md"
                    onClick={resetForm}
                  >
                    Cancel
                  </Button>
                )}
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
