"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, FileCheck2, ShieldAlert } from "lucide-react";
import { useOptionalAuth } from "@/components/auth/AuthProvider";
import { PatientPortalNav } from "@/components/patients/PatientPortalNav";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { Input } from "@/components/ui/Input";
import { LoadingState } from "@/components/ui/LoadingState";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { ApiClientError } from "@/lib/api/client";
import {
  fetchMyConsents,
  grantMyConsent,
  withdrawMyConsent,
} from "@/lib/api/patients";
import type { ConsentType, PatientConsentHistoryResponse } from "@/lib/api/types";

const CONSENT_LABELS: Record<ConsentType, { title: string; summary: string }> = {
  ai_screening: {
    title: "AI Retinal Screening",
    summary:
      "Authorizes AI-assisted DR image screening. Does NOT grant research use or external sharing.",
  },
  clinical_data_storage: {
    title: "Clinical Record Storage",
    summary:
      "Authorizes longitudinal clinical profile & screening history persistence inside RetinaRisk AI.",
  },
  clinic_sharing: {
    title: "Clinic Team Sharing",
    summary:
      "Authorizes sharing screening data with an explicitly associated clinic care team.",
  },
  research_deidentified: {
    title: "De-Identified Research Use",
    summary:
      "Separate opt-in for future de-identified research cohorts (never implied by AI screening).",
  },
};

export default function MyConsentsPage() {
  const auth = useOptionalAuth();
  const [data, setData] = useState<PatientConsentHistoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [consentType, setConsentType] = useState<ConsentType>("ai_screening");
  const [purpose, setPurpose] = useState(
    "Authorize AI-assisted diabetic retinopathy screening support."
  );
  const [documentVersion, setDocumentVersion] = useState("v1.0-2026-12");
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  const [withdrawTargetId, setWithdrawTargetId] = useState<string | null>(null);
  const [withdrawReason, setWithdrawReason] = useState("");
  const [withdrawing, setWithdrawing] = useState(false);

  const loadConsents = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchMyConsents(signal);
      setData(res);
    } catch (err) {
      if (err instanceof ApiClientError && err.code === "request_cancelled") {
        return;
      }
      setError(
        err instanceof Error ? err.message : "Unable to load consent history."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchMyConsents(controller.signal)
      .then((res) => {
        setData(res);
        setError(null);
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setError(
          err instanceof Error ? err.message : "Unable to load consent history."
        );
      })
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, []);

  const handleGrantSubmit = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();
    if (submitting) return;
    setActionError(null);
    setActionSuccess(null);

    if (purpose.trim().length < 5) {
      setActionError("Consent purpose must be at least 5 characters.");
      return;
    }

    setSubmitting(true);
    try {
      await grantMyConsent(
        {
          consent_type: consentType,
          purpose: purpose.trim(),
          document_version: documentVersion.trim() || "v1.0-2026-12",
        },
        auth?.csrfToken
      );
      setActionSuccess(
        `Granted ${CONSENT_LABELS[consentType].title} (${documentVersion.trim()}).`
      );
      await loadConsents();
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Unable to record consent."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmWithdraw = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();
    if (!withdrawTargetId || withdrawing) return;
    setWithdrawing(true);
    setActionError(null);
    setActionSuccess(null);
    try {
      await withdrawMyConsent(
        withdrawTargetId,
        { withdrawal_reason: withdrawReason.trim() || null },
        auth?.csrfToken
      );
      setWithdrawTargetId(null);
      setWithdrawReason("");
      setActionSuccess("Consent withdrawn cleanly and logged.");
      await loadConsents();
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Unable to withdraw consent."
      );
    } finally {
      setWithdrawing(false);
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
        title="Versioned Consent Management"
        description="Each consent purpose is independent. Granting AI screening consent never authorizes research use or third-party sharing."
        badgeText="Audit Tracked"
      />

      <PatientPortalNav />

      {loading ? (
        <LoadingState
          title="Loading versioned consents..."
          description="Fetching independent consent statuses and history."
        />
      ) : error ? (
        <ErrorState
          title="Unable to Load Consents"
          description={error}
          action={
            <Button variant="outline" size="sm" onClick={() => void loadConsents()}>
              Retry
            </Button>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
            {(data?.effective_statuses ?? []).map((item) => {
              const meta = CONSENT_LABELS[item.consent_type];
              return (
                <Card key={item.consent_type} padding="md" className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-[#0F172A]">
                      {meta.title}
                    </span>
                    <Badge tone={item.is_granted_active ? "success" : "neutral"}>
                      {item.is_granted_active ? "Active" : "Not Granted"}
                    </Badge>
                  </div>
                  <p className="text-xs text-[#475569] leading-relaxed">
                    {meta.summary}
                  </p>
                  {item.latest_document_version && (
                    <p className="font-mono text-[11px] text-[#64748B]">
                      Latest: {item.latest_document_version} ({item.latest_status})
                    </p>
                  )}
                </Card>
              );
            })}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <Card padding="md" className="lg:col-span-5 space-y-4">
              <div className="flex items-center gap-2 border-b border-[#E2E8F0] pb-3">
                <FileCheck2
                  className="h-4 w-4 text-[#2563EB]"
                  aria-hidden="true"
                />
                <h2 className="text-base font-bold text-[#0F172A]">
                  Record New Consent Version
                </h2>
              </div>

              <form onSubmit={handleGrantSubmit} className="space-y-3.5">
                {actionError && (
                  <div
                    role="alert"
                    className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs font-semibold text-[#B91C1C]"
                  >
                    {actionError}
                  </div>
                )}
                {actionSuccess && (
                  <div
                    role="status"
                    className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5] px-3 py-2 text-xs font-semibold text-[#065F46] flex items-center gap-2"
                  >
                    <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                    {actionSuccess}
                  </div>
                )}

                <Select
                  label="Consent Scope"
                  value={consentType}
                  onChange={(e) => {
                    const nextType = e.target.value as ConsentType;
                    setConsentType(nextType);
                    setPurpose(CONSENT_LABELS[nextType].summary);
                  }}
                  options={[
                    { value: "ai_screening", label: "AI Retinal Screening" },
                    {
                      value: "clinical_data_storage",
                      label: "Clinical Record Storage",
                    },
                    { value: "clinic_sharing", label: "Clinic Team Sharing" },
                    {
                      value: "research_deidentified",
                      label: "De-Identified Research Use",
                    },
                  ]}
                />

                <Input
                  label="Document Version"
                  value={documentVersion}
                  onChange={(e) => setDocumentVersion(e.target.value)}
                />

                <div>
                  <label
                    htmlFor="consentPurpose"
                    className="block text-xs font-semibold text-[#334155] mb-1.5"
                  >
                    Purpose Statement
                  </label>
                  <textarea
                    id="consentPurpose"
                    rows={3}
                    value={purpose}
                    onChange={(e) => setPurpose(e.target.value)}
                    className="w-full rounded-xl border border-[#E2E8F0] bg-white p-2.5 text-sm text-[#0F172A]"
                  />
                </div>

                <Button
                  type="submit"
                  variant="primary"
                  size="md"
                  fullWidth
                  disabled={submitting}
                >
                  {submitting ? "Recording..." : "Grant Consent Version"}
                </Button>
              </form>
            </Card>

            <Card padding="md" className="lg:col-span-7 space-y-4">
              <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
                <h2 className="text-base font-bold text-[#0F172A]">
                  Consent Version History
                </h2>
                <Badge tone="neutral">
                  {(data?.history ?? []).length} Records
                </Badge>
              </div>

              {!data || data.history.length === 0 ? (
                <EmptyState
                  title="No consent records yet"
                  description="Granted and withdrawn consent versions appear here with timestamps."
                />
              ) : (
                <div className="space-y-3">
                  {data.history.map((rec) => {
                    const active =
                      rec.status === "granted" && rec.withdrawn_at === null;
                    return (
                      <div
                        key={rec.id}
                        className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-xs space-y-2"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-[#0F172A]">
                              {CONSENT_LABELS[rec.consent_type].title}
                            </span>
                            <Badge tone={active ? "success" : "danger"}>
                              {rec.status}
                            </Badge>
                            <Badge tone="neutral">{rec.document_version}</Badge>
                          </div>
                          {active && (
                            <Button
                              variant="outline"
                              size="sm"
                              className="text-[#B91C1C] border-[#FECACA] hover:bg-[#FEF2F2]"
                              onClick={() => {
                                setWithdrawTargetId(rec.id);
                                setWithdrawReason("");
                              }}
                            >
                              Withdraw
                            </Button>
                          )}
                        </div>
                        <p className="text-[#334155]">{rec.purpose}</p>
                        <p className="text-[#64748B]">
                          Granted: {rec.granted_at.slice(0, 19).replace("T", " ")}
                          {rec.withdrawn_at
                            ? ` • Withdrawn: ${rec.withdrawn_at.slice(0, 19).replace("T", " ")}`
                            : ""}
                        </p>
                        {rec.withdrawal_reason && (
                          <p className="text-[#991B1B]">
                            Withdrawal reason: {rec.withdrawal_reason}
                          </p>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </Card>
          </div>
        </>
      )}

      <Modal
        open={Boolean(withdrawTargetId)}
        onClose={() => setWithdrawTargetId(null)}
        title="Withdraw Patient Consent"
        subtitle="Withdrawn consent immediately revokes active authorization for this scope."
      >
        <form onSubmit={handleConfirmWithdraw} className="space-y-4">
          <div className="rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs text-[#92400E] flex items-start gap-2">
            <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
            <span>
              Withdrawal is recorded permanently in the consent audit history.
            </span>
          </div>
          <Input
            label="Withdrawal Reason (Optional)"
            value={withdrawReason}
            onChange={(e) => setWithdrawReason(e.target.value)}
            placeholder="e.g. No longer participating"
          />
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setWithdrawTargetId(null)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="secondary"
              size="sm"
              className="bg-[#DC2626] border-[#DC2626] hover:bg-[#B91C1C]"
              disabled={withdrawing}
            >
              {withdrawing ? "Withdrawing..." : "Confirm Withdrawal"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
