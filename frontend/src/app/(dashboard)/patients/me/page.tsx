"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, Save } from "lucide-react";
import { useOptionalAuth } from "@/components/auth/AuthProvider";
import { PatientPortalNav } from "@/components/patients/PatientPortalNav";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorState } from "@/components/ui/ErrorState";
import { Input } from "@/components/ui/Input";
import { LoadingState } from "@/components/ui/LoadingState";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { ApiClientError } from "@/lib/api/client";
import {
  createMyPatientProfile,
  fetchMyPatientProfile,
  updateMyPatientProfile,
} from "@/lib/api/patients";
import type { PatientProfileResponse, PatientSex } from "@/lib/api/types";

export default function MyPatientProfilePage() {
  const auth = useOptionalAuth();
  const [profile, setProfile] = useState<PatientProfileResponse | null>(null);
  const [missingProfile, setMissingProfile] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [displayName, setDisplayName] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [sex, setSex] = useState<string>("");
  const [contactPhone, setContactPhone] = useState("");
  const [emergencyName, setEmergencyName] = useState("");
  const [emergencyPhone, setEmergencyPhone] = useState("");

  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchMyPatientProfile(controller.signal)
      .then((res) => {
        setProfile(res);
        setMissingProfile(false);
        setDisplayName(res.display_name);
        setDateOfBirth(res.date_of_birth ?? "");
        setSex(res.sex ?? "");
        setContactPhone(res.contact_phone ?? "");
        setEmergencyName(res.emergency_contact_name ?? "");
        setEmergencyPhone(res.emergency_contact_phone ?? "");
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        if (err instanceof ApiClientError && err.status === 404) {
          setMissingProfile(true);
          setDisplayName(auth?.user?.full_name ?? "");
          return;
        }
        setLoadError(
          err instanceof Error ? err.message : "Unable to load patient profile."
        );
      })
      .finally(() => setLoading(false));

    return () => controller.abort();
  }, [auth?.user?.full_name]);

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (saving) return;
    setSaveError(null);
    setSaveSuccess(null);

    if (displayName.trim().length < 2) {
      setSaveError("Display name must contain at least 2 characters.");
      return;
    }

    const payload = {
      display_name: displayName.trim(),
      date_of_birth: dateOfBirth.trim() || null,
      sex: (sex || null) as PatientSex | null,
      contact_phone: contactPhone.trim() || null,
      emergency_contact_name: emergencyName.trim() || null,
      emergency_contact_phone: emergencyPhone.trim() || null,
    };

    setSaving(true);
    try {
      const saved = missingProfile
        ? await createMyPatientProfile(payload, auth?.csrfToken)
        : await updateMyPatientProfile(payload, auth?.csrfToken);
      setProfile(saved);
      setMissingProfile(false);
      setSaveSuccess(
        missingProfile
          ? `Patient profile created (${saved.patient_ref}).`
          : "Patient profile updated."
      );
    } catch (err) {
      setSaveError(
        err instanceof Error ? err.message : "Unable to save patient profile."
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
          Back to Patient Hub
        </Link>
      </div>

      <PageHeader
        title="My Patient Profile"
        description="Manage only necessary demographic and emergency contact details linked 1:1 with your account."
        badgeText={profile ? profile.patient_ref : "Onboarding"}
      />

      <PatientPortalNav />

      {loading ? (
        <LoadingState
          title="Loading your patient profile..."
          description="Fetching your saved demographic details."
        />
      ) : loadError ? (
        <ErrorState title="Access or Loading Error" description={loadError} />
      ) : (
        <Card padding="md">
          <form onSubmit={handleSubmit} className="space-y-4">
            {saveError && (
              <div
                role="alert"
                className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 text-xs font-semibold text-[#B91C1C]"
              >
                {saveError}
              </div>
            )}
            {saveSuccess && (
              <div
                role="status"
                className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] px-3.5 py-2.5 text-xs font-semibold text-[#065F46] flex items-center gap-2"
              >
                <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                {saveSuccess}
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Input
                label="Display Name"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="Preferred full name"
              />
              <Input
                label="Date of Birth (Optional)"
                type="date"
                value={dateOfBirth}
                onChange={(e) => setDateOfBirth(e.target.value)}
              />
              <Select
                label="Sex (Optional Clinical Context)"
                value={sex}
                onChange={(e) => setSex(e.target.value)}
                options={[
                  { value: "", label: "Not specified" },
                  { value: "female", label: "Female" },
                  { value: "male", label: "Male" },
                  { value: "other", label: "Other" },
                  { value: "prefer_not_to_say", label: "Prefer not to say" },
                ]}
              />
              <Input
                label="Contact Phone (Optional)"
                value={contactPhone}
                onChange={(e) => setContactPhone(e.target.value)}
                placeholder="+880..."
              />
              <Input
                label="Emergency Contact Name (Optional)"
                value={emergencyName}
                onChange={(e) => setEmergencyName(e.target.value)}
              />
              <Input
                label="Emergency Contact Phone (Optional)"
                value={emergencyPhone}
                onChange={(e) => setEmergencyPhone(e.target.value)}
              />
            </div>

            <div className="flex items-center justify-between pt-2">
              {profile ? (
                <Badge tone="neutral">
                  Assigned Reference: {profile.patient_ref}
                </Badge>
              ) : (
                <span className="text-xs text-[#64748B]">
                  A unique patient reference ID will be generated on save.
                </span>
              )}
              <Button type="submit" variant="primary" size="md" disabled={saving}>
                <Save className="h-4 w-4" aria-hidden="true" />
                {saving
                  ? "Saving..."
                  : missingProfile
                    ? "Create Profile"
                    : "Save Changes"}
              </Button>
            </div>
          </form>
        </Card>
      )}
    </div>
  );
}
