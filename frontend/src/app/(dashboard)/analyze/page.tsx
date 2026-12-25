"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  ScanEye,
  ShieldAlert,
  Sparkles,
  XCircle,
} from "lucide-react";
import { formatRoleLabel, useOptionalAuth } from "@/components/auth/AuthProvider";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { FileUploader } from "@/components/ui/FileUploader";
import { ImagePreview } from "@/components/ui/ImagePreview";
import { PageHeader } from "@/components/ui/PageHeader";
import { Select } from "@/components/ui/Select";
import { StageIndicator } from "@/components/ui/StageIndicator";
import { ICDR_STAGES } from "@/constants/icdr";
import { ApiClientError } from "@/lib/api/client";
import { fetchBackendHealth, submitUnifiedAnalysis } from "@/lib/api/analysis";
import { useWorkspacePreferences } from "@/lib/workspace-prefs";
import {
  fetchClinicPatients,
  fetchMyConsents,
  fetchMyPatientProfile,
} from "@/lib/api/patients";
import type {
  ClinicPatientDirectoryItem,
  HealthResponse,
  PatientConsentHistoryResponse,
  PatientProfileResponse,
  UnifiedAnalysisResponse,
  ValidationSummary,
} from "@/lib/api/types";
import { saveRealAnalysis } from "@/lib/real-analysis-store";
import { SAMPLE_FUNDUS_OPTIONS } from "@/mock-data/workspace";
import type {
  EyeSide,
  IcdrGrade,
  ModelVariant,
  QualityCheckState,
} from "@/types/retinal";

const MAX_FILE_BYTES = 20 * 1024 * 1024;
const ALLOWED_TYPES = new Set([
  "image/png",
  "image/jpeg",
  "image/jpg",
  "image/bmp",
  "image/tiff",
  "image/webp",
]);
const ALLOWED_EXT_RE = /\.(png|jpe?g|bmp|tiff?|webp)$/i;
const STAFF_UPLOAD_ROLES = new Set(["technician", "ophthalmologist"]);

type RequestPhase =
  | "idle"
  | "submitting"
  | "analyzing"
  | "completed"
  | "partial"
  | "failed"
  | "cancelled";

async function fileToPreviewDataUrl(file: File): Promise<string | null> {
  if (typeof FileReader === "undefined") return null;
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => {
      resolve(typeof reader.result === "string" ? reader.result : null);
    };
    reader.onerror = () => resolve(null);
    reader.readAsDataURL(file);
  });
}

function generateIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `scan-${crypto.randomUUID()}`;
  }
  return `scan-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export default function AnalyzePage() {
  const router = useRouter();
  const auth = useOptionalAuth();
  const user = auth?.user ?? null;

  const abortControllerRef = useRef<AbortController | null>(null);
  const stageTimerRef = useRef<ReturnType<typeof globalThis.setTimeout> | null>(null);
  const submittingLockRef = useRef(false);

  useEffect(() => {
    return () => {
      if (stageTimerRef.current !== null) {
        globalThis.clearTimeout(stageTimerRef.current);
        stageTimerRef.current = null;
      }
    };
  }, []);
  const idempotencyKeyRef = useRef<string>(generateIdempotencyKey());

  const [backendHealth, setBackendHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  // Role-based Patient & Clinic persistence context
  const staffMemberships = useMemo(
    () =>
      (user?.clinic_memberships ?? []).filter(
        (m) =>
          m.membership_status === "active" && STAFF_UPLOAD_ROLES.has(m.role)
      ),
    [user]
  );
  const isStaffUploader = staffMemberships.length > 0;
  const isPatientUploader = Boolean(
    user &&
      !isStaffUploader &&
      (user.system_role === "patient" || user.roles.includes("patient"))
  );
  const isRestrictedRole = Boolean(user && !isStaffUploader && !isPatientUploader);

  const [selectedClinicId, setSelectedClinicId] = useState<string>("");
  const activeClinicId =
    selectedClinicId || staffMemberships[0]?.clinic_id || "";
  const [clinicPatients, setClinicPatients] = useState<
    ClinicPatientDirectoryItem[]
  >([]);
  const [selectedPatientId, setSelectedPatientId] = useState<string>("");
  const [patientContextError, setPatientContextError] = useState<string | null>(
    null
  );

  const [myProfile, setMyProfile] = useState<PatientProfileResponse | null>(
    null
  );
  const [myConsents, setMyConsents] =
    useState<PatientConsentHistoryResponse | null>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [imageName, setImageName] = useState<string>("");
  const [imageMeta, setImageMeta] = useState<string>("");
  const [isSamplePlaceholder, setIsSamplePlaceholder] = useState(false);

  const [uploadError, setUploadError] = useState<string | null>(null);
  const [qualityState, setQualityState] = useState<QualityCheckState>("idle");
  const [backendValidation, setBackendValidation] =
    useState<ValidationSummary | null>(null);

  // Submission & clinical RAG parameters
  const workspacePrefs = useWorkspacePreferences();
  const [eyeSide, setEyeSide] = useState<EyeSide>("Right Eye (OD)");
  const [modelVariantOverride, setModelVariantOverride] =
    useState<ModelVariant | null>(null);
  const modelVariant = modelVariantOverride ?? workspacePrefs.defaultBackbone;
  const [clinicalQuestion, setClinicalQuestion] = useState("");
  const [topK, setTopK] = useState("5");
  const [icdrFilter, setIcdrFilter] = useState<string>("ALL");
  const [formErrors, setFormErrors] = useState<Record<string, string>>({});

  // Request lifecycle state
  const [phase, setPhase] = useState<RequestPhase>("idle");
  const [requestError, setRequestError] = useState<string | null>(null);
  const [completedResult, setCompletedResult] =
    useState<UnifiedAnalysisResponse | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchBackendHealth(controller.signal)
      .then((res) => {
        setBackendHealth(res);
        setHealthError(null);
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setHealthError(
          err instanceof Error
            ? err.message
            : "Unable to verify backend readiness."
        );
      });

    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!isStaffUploader || !activeClinicId) return;
    const controller = new AbortController();
    fetchClinicPatients(activeClinicId, controller.signal)
      .then((res) => {
        setClinicPatients(res.patients);
        setPatientContextError(null);
        setSelectedPatientId((prev) =>
          prev && res.patients.some((p) => p.patient_id === prev)
            ? prev
            : (res.patients[0]?.patient_id ?? "")
        );
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setClinicPatients([]);
        setPatientContextError(
          err instanceof Error
            ? err.message
            : "Unable to load enrolled clinic patients."
        );
      });
    return () => controller.abort();
  }, [isStaffUploader, activeClinicId]);

  useEffect(() => {
    if (!isPatientUploader) return;
    const controller = new AbortController();
    fetchMyPatientProfile(controller.signal)
      .then((profileRes) => {
        setMyProfile(profileRes);
        return fetchMyConsents(controller.signal).then((consentRes) => {
          setMyConsents(consentRes);
          setPatientContextError(null);
        });
      })
      .catch((err) => {
        if (err instanceof ApiClientError && err.code === "request_cancelled") {
          return;
        }
        setMyProfile(null);
        setMyConsents(null);
        setPatientContextError(
          err instanceof Error
            ? err.message
            : "Complete your patient profile before screening."
        );
      });
    return () => controller.abort();
  }, [isPatientUploader]);

  useEffect(() => {
    return () => {
      if (imageUrl && imageUrl.startsWith("blob:")) {
        URL.revokeObjectURL(imageUrl);
      }
    };
  }, [imageUrl]);

  useEffect(() => {
    return () => {
      abortControllerRef.current?.abort();
    };
  }, []);

  const handleFileSelect = (file: File) => {
    setUploadError(null);
    setRequestError(null);
    setCompletedResult(null);
    setBackendValidation(null);
    setPhase("idle");
    idempotencyKeyRef.current = generateIdempotencyKey();

    const mime = (file.type || "").toLowerCase();
    const validMime = mime ? ALLOWED_TYPES.has(mime) : false;
    const validExt = ALLOWED_EXT_RE.test(file.name || "");
    if (!validMime && !validExt) {
      setSelectedFile(null);
      setUploadError(
        "Unsupported file format. Please upload a PNG or JPG/JPEG image. Supported alternatives: BMP, TIFF, WEBP."
      );
      setQualityState("invalid");
      return;
    }

    if (file.size === 0) {
      setSelectedFile(null);
      setUploadError("Selected file is empty (0 bytes).");
      setQualityState("invalid");
      return;
    }

    if (file.size > MAX_FILE_BYTES) {
      setSelectedFile(null);
      setUploadError(
        "File exceeds the 20 MB limit. Please select a smaller image."
      );
      setQualityState("invalid");
      return;
    }

    if (imageUrl && imageUrl.startsWith("blob:")) {
      URL.revokeObjectURL(imageUrl);
    }

    const objectUrl = URL.createObjectURL(file);
    setSelectedFile(file);
    setImageUrl(objectUrl);
    setImageName(file.name);
    setImageMeta(
      `${(file.size / 1024).toFixed(1)} KB • ${file.type || "image"}`
    );
    setIsSamplePlaceholder(false);
    setQualityState("valid");
  };

  const handleSampleSelect = (sampleId: string) => {
    const sample = SAMPLE_FUNDUS_OPTIONS.find((item) => item.id === sampleId);
    if (!sample) return;

    setUploadError(null);
    setRequestError(null);
    setCompletedResult(null);
    setBackendValidation(null);
    setPhase("idle");

    if (imageUrl && imageUrl.startsWith("blob:")) {
      URL.revokeObjectURL(imageUrl);
    }
    setSelectedFile(null);
    setImageUrl(sample.imageUrl);
    setImageName(`${sample.id}.svg`);
    setImageMeta("UI Preview Placeholder (SVG — not submitted to backend)");
    setIsSamplePlaceholder(true);
    setQualityState("idle");
  };

  const handleRemoveImage = () => {
    if (imageUrl && imageUrl.startsWith("blob:")) {
      URL.revokeObjectURL(imageUrl);
    }
    setSelectedFile(null);
    setImageUrl(null);
    setImageName("");
    setImageMeta("");
    setIsSamplePlaceholder(false);
    setUploadError(null);
    setQualityState("idle");
    setBackendValidation(null);
    setRequestError(null);
    setCompletedResult(null);
    setPhase("idle");
  };

  const validateInputs = (): boolean => {
    const errors: Record<string, string> = {};
    const trimmedQ = clinicalQuestion.trim();
    if (
      clinicalQuestion.length > 0 &&
      trimmedQ.length > 0 &&
      trimmedQ.length < 3
    ) {
      errors.clinicalQuestion =
        "Clinical question must be at least 3 characters (or leave empty to skip Clinical RAG).";
    } else if (trimmedQ.length > 1000) {
      errors.clinicalQuestion =
        "Clinical question cannot exceed 1000 characters.";
    }
    if (isStaffUploader && !selectedPatientId) {
      errors.patient =
        "Select an enrolled patient from the authorized clinic before submitting.";
    }
    setFormErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleCancel = () => {
    abortControllerRef.current?.abort();
    submittingLockRef.current = false;
    setPhase("cancelled");
    setRequestError("Analysis request cancelled before completion.");
  };

  const selectedStaffPatient = clinicPatients.find(
    (p) => p.patient_id === selectedPatientId
  );

  const patientConsentsReady = useMemo(() => {
    if (!myConsents) return { ai: false, storage: false };
    const map = new Map(
      myConsents.effective_statuses.map((s) => [
        s.consent_type,
        s.is_granted_active,
      ])
    );
    return {
      ai: map.get("ai_screening") ?? false,
      storage: map.get("clinical_data_storage") ?? false,
    };
  }, [myConsents]);

  const handleSubmitAnalysis = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();
    if (submittingLockRef.current) return;
    if (!selectedFile || isSamplePlaceholder) return;
    if (!validateInputs()) return;

    submittingLockRef.current = true;
    setRequestError(null);
    setCompletedResult(null);
    setBackendValidation(null);
    setPhase("submitting");
    setQualityState("checking");

    const controller = new AbortController();
    abortControllerRef.current = controller;

    if (stageTimerRef.current !== null) {
      globalThis.clearTimeout(stageTimerRef.current);
    }
    const stageTimer = globalThis.setTimeout(() => {
      stageTimerRef.current = null;
      setPhase((prev) => (prev === "submitting" ? "analyzing" : prev));
    }, 250);
    stageTimerRef.current = stageTimer;

    try {
      const parsedGrade =
        icdrFilter === "ALL" ? null : (Number(icdrFilter) as IcdrGrade);
      const previewDataUrl = await fileToPreviewDataUrl(selectedFile);

      const shouldPersist = Boolean(auth?.user && (isStaffUploader || isPatientUploader));
      const targetPatientId = isStaffUploader
        ? selectedPatientId
        : isPatientUploader
          ? myProfile?.id
          : undefined;
      const targetClinicId = isStaffUploader ? activeClinicId : undefined;

      const response = await submitUnifiedAnalysis(
        {
          file: selectedFile,
          modelVariant,
          clinicalQuestion: clinicalQuestion.trim() || undefined,
          topK: Number(topK),
          icdrGrade: parsedGrade,
          useBenGraham: true,
          includeGradcam: true,
          patientId: targetPatientId,
          clinicId: targetClinicId,
          eyeSide,
          persistScan: shouldPersist,
          idempotencyKey: shouldPersist ? idempotencyKeyRef.current : undefined,
          csrfToken: auth?.csrfToken,
        },
        controller.signal
      );

      setBackendValidation(response.validation);
      setQualityState(response.validation.category);
      setPhase(response.status === "partial" ? "partial" : "completed");
      setCompletedResult(response);

      saveRealAnalysis(response, {
        patientId:
          response.patient_ref ||
          selectedStaffPatient?.patient_ref ||
          myProfile?.patient_ref,
        patientLabel:
          selectedStaffPatient?.display_name || myProfile?.display_name,
        eyeSide,
        fileName: selectedFile.name,
        imagePreviewUrl: previewDataUrl ?? imageUrl,
      });
    } catch (err) {
      if (err instanceof ApiClientError) {
        if (err.code === "request_cancelled") {
          setPhase("cancelled");
          setQualityState("valid");
          setRequestError(err.message);
          return;
        }
        setPhase("failed");
        setRequestError(err.message);
        if (err.validation) {
          setBackendValidation(err.validation);
          setQualityState(err.validation.category);
        } else {
          setQualityState("valid");
        }
        return;
      }

      setPhase("failed");
      setQualityState("valid");
      setRequestError(
        err instanceof Error
          ? err.message
          : "Unexpected error submitting retinal image for analysis."
      );
    } finally {
      globalThis.clearTimeout(stageTimer);
      if (stageTimerRef.current === stageTimer) {
        stageTimerRef.current = null;
      }
      submittingLockRef.current = false;
    }
  };

  const isBusy = phase === "submitting" || phase === "analyzing";
  const canSubmit =
    Boolean(selectedFile) &&
    !isSamplePlaceholder &&
    !isBusy &&
    !isRestrictedRole;

  const targetResultId =
    completedResult?.persisted_analysis_id || completedResult?.request_id;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Retinal Image Analysis Workspace"
        description="Upload a color retinal fundus scan to run quality gating, Hybrid CNN-CBAM grading, Grad-CAM explainability, Visual RAG, Clinical RAG, and consent-verified scan persistence."
        badgeText={
          backendHealth?.status === "ok"
            ? "FastAPI Connected"
            : healthError
              ? "Backend Unreachable"
              : "Checking Backend"
        }
      />

      {healthError ? (
        <div
          role="alert"
          className="rounded-2xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 flex items-start gap-3 text-xs text-[#991B1B]"
        >
          <XCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
          <div>
            <p className="font-bold">FastAPI Backend Unavailable</p>
            <p className="mt-0.5">{healthError}</p>
          </div>
        </div>
      ) : backendHealth ? (
        <div className="rounded-2xl border border-[#BFDBFE] bg-[#EFF6FF]/60 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-[#1E3A8A]">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <span>
              Connected to <strong>{backendHealth.app_name}</strong> (v
              {backendHealth.version}) • Active Model:{" "}
              <code className="font-mono font-semibold">
                {backendHealth.model.active_variant}
              </code>{" "}
              ({backendHealth.device.resolved.toUpperCase()})
            </span>
          </div>
          <Badge tone={backendHealth.model.ready ? "success" : "warning"}>
            {backendHealth.model.ready ? "Model Ready" : "Model Degraded"}
          </Badge>
        </div>
      ) : null}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-6 space-y-6">
          <Card padding="md">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3.5 mb-4 border-b border-[#E2E8F0]">
              <div>
                <h2 className="text-base font-bold text-[#0F172A]">
                  1. Retinal Fundus Upload
                </h2>
                <p className="text-xs text-[#475569]">
                  PNG, JPG, JPEG, BMP, TIFF, or WEBP up to 20 MB
                </p>
              </div>
              <Badge tone="neutral">Private Storage</Badge>
            </div>

            {!imageUrl ? (
              <FileUploader
                onFileSelect={handleFileSelect}
                accept="image/png,image/jpeg,image/jpg,image/bmp,image/tiff,image/webp"
                error={uploadError}
              />
            ) : (
              <ImagePreview
                src={imageUrl}
                alt="Uploaded retinal fundus preview"
                fileName={imageName}
                fileMeta={imageMeta}
                onReplace={handleRemoveImage}
                onRemove={handleRemoveImage}
              />
            )}

            <div className="mt-5 pt-4 border-t border-[#E2E8F0]">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#475569] mb-2">
                Or Inspect a UI Placeholder Preview (SVG Only — Non-Inference)
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                {SAMPLE_FUNDUS_OPTIONS.map((sample) => {
                  const selected = imageName === `${sample.id}.svg`;
                  return (
                    <button
                      key={sample.id}
                      type="button"
                      onClick={() => handleSampleSelect(sample.id)}
                      className={`text-left rounded-xl border p-2.5 transition-all cursor-pointer ${
                        selected
                          ? "border-[#2563EB] bg-[#EFF6FF]"
                          : "border-[#E2E8F0] bg-[#F8FAFC] hover:bg-white hover:border-[#CBD5E1]"
                      }`}
                    >
                      <div className="text-xs font-bold text-[#0F172A] truncate">
                        {sample.label.split("—")[0]}
                      </div>
                      <div className="text-[11px] text-[#475569] truncate mt-0.5">
                        {sample.label.split("—")[1]}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </Card>

          <Card padding="md">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3.5 mb-4 border-b border-[#E2E8F0]">
              <div>
                <h2 className="text-base font-bold text-[#0F172A]">
                  2. Quality &amp; OOD Validation Gate
                </h2>
                <p className="text-xs text-[#475569]">
                  Enforced server-side by ImageValidationService before persistence
                </p>
              </div>
              <Badge
                tone={
                  qualityState === "valid"
                    ? "success"
                    : qualityState === "checking"
                      ? "primary"
                      : qualityState === "low_quality" || qualityState === "ood"
                        ? "warning"
                        : qualityState === "invalid"
                          ? "danger"
                          : "neutral"
                }
              >
                {qualityState === "checking"
                  ? "Validating on Backend..."
                  : backendValidation
                    ? backendValidation.is_valid
                      ? "Verified Fundus Scan"
                      : `Rejected (${backendValidation.category})`
                    : selectedFile
                      ? "Ready for Backend Gate"
                      : isSamplePlaceholder
                        ? "SVG Placeholder Only"
                        : "Awaiting Retinal Scan"}
              </Badge>
            </div>

            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 flex items-start gap-3">
              {qualityState === "checking" ? (
                <Loader2
                  className="h-5 w-5 text-[#2563EB] animate-spin shrink-0 mt-0.5"
                  aria-hidden="true"
                />
              ) : backendValidation?.is_valid ? (
                <CheckCircle2
                  className="h-5 w-5 text-[#10B981] shrink-0 mt-0.5"
                  aria-hidden="true"
                />
              ) : backendValidation && !backendValidation.is_valid ? (
                <AlertTriangle
                  className="h-5 w-5 text-[#EF4444] shrink-0 mt-0.5"
                  aria-hidden="true"
                />
              ) : qualityState === "invalid" ? (
                <XCircle
                  className="h-5 w-5 text-[#EF4444] shrink-0 mt-0.5"
                  aria-hidden="true"
                />
              ) : (
                <ShieldAlert
                  className="h-5 w-5 text-[#475569] shrink-0 mt-0.5"
                  aria-hidden="true"
                />
              )}

              <div className="space-y-1.5 min-w-0">
                <p className="text-sm font-bold text-[#0F172A]">
                  {backendValidation
                    ? backendValidation.reason
                    : isSamplePlaceholder
                      ? "SVG sample selected for preview only. Upload a real PNG or JPEG fundus image to run AI analysis."
                      : selectedFile
                        ? "Client file checks passed. Submitting validates image quality, verifies patient consent, stores scan privately, and runs AI analysis."
                        : "Select a real retinal fundus image to validate and analyze."}
                </p>

                {backendValidation && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {backendValidation.passed_checks.map((chk) => (
                      <Badge key={`pass-${chk}`} tone="success">
                        ✓ {chk}
                      </Badge>
                    ))}
                    {backendValidation.failed_checks.map((chk) => (
                      <Badge key={`fail-${chk}`} tone="danger">
                        ✕ {chk}
                      </Badge>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </Card>
        </div>

        <div className="lg:col-span-6 space-y-6">
          <Card padding="md">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3.5 mb-4 border-b border-[#E2E8F0]">
              <div>
                <h2 className="text-base font-bold text-[#0F172A]">
                  3. Patient Context &amp; Screening Options
                </h2>
                <p className="text-xs text-[#475569]">
                  Enforces role permissions and active AI/storage consent
                </p>
              </div>
              <Badge tone="primary">POST /api/v1/analysis</Badge>
            </div>

            {isRestrictedRole && user && (
              <div
                role="alert"
                className="mb-4 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-3.5 text-xs text-[#991B1B]"
              >
                <strong>Upload Restricted:</strong> Role{" "}
                <strong>{formatRoleLabel(user.roles[0])}</strong> is not
                authorized to initiate persistent patient screening uploads.
              </div>
            )}

            {patientContextError && (
              <div
                role="alert"
                className="mb-4 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3.5 text-xs text-[#92400E]"
              >
                {patientContextError}{" "}
                {isPatientUploader && (
                  <Link href="/patients/me" className="font-bold underline">
                    Open Patient Profile
                  </Link>
                )}
              </div>
            )}

            {isStaffUploader && (
              <div className="mb-4 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Select
                    label="Authorized Clinic"
                    value={activeClinicId}
                    onChange={(e) => setSelectedClinicId(e.target.value)}
                    options={staffMemberships.map((m) => ({
                      value: m.clinic_id,
                      label: `${m.clinic_name} (${formatRoleLabel(m.role)})`,
                    }))}
                  />
                  <Select
                    label="Enrolled Patient"
                    value={selectedPatientId}
                    onChange={(e) => setSelectedPatientId(e.target.value)}
                    options={
                      clinicPatients.length > 0
                        ? clinicPatients.map((p) => ({
                            value: p.patient_id,
                            label: `${p.patient_ref} — ${p.display_name}`,
                          }))
                        : [{ value: "", label: "No enrolled patients found" }]
                    }
                  />
                </div>
                {selectedStaffPatient && (
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="text-[#475569]">
                      Screening Consent Status:
                    </span>
                    <Badge
                      tone={
                        selectedStaffPatient.ai_screening_consent_granted
                          ? "success"
                          : "danger"
                      }
                    >
                      {selectedStaffPatient.ai_screening_consent_granted
                        ? "AI Screening Consent Active"
                        : "AI Screening Consent Missing"}
                    </Badge>
                  </div>
                )}
                {formErrors.patient && (
                  <p role="alert" className="text-xs font-semibold text-[#B91C1C]">
                    {formErrors.patient}
                  </p>
                )}
              </div>
            )}

            {isPatientUploader && myProfile && (
              <div className="mb-4 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-[#0F172A]">
                    Patient: {myProfile.display_name} ({myProfile.patient_ref})
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    <Badge tone={patientConsentsReady.ai ? "success" : "danger"}>
                      AI Consent: {patientConsentsReady.ai ? "Active" : "Missing"}
                    </Badge>
                    <Badge
                      tone={patientConsentsReady.storage ? "success" : "danger"}
                    >
                      Storage Consent:{" "}
                      {patientConsentsReady.storage ? "Active" : "Missing"}
                    </Badge>
                  </div>
                </div>
                {(!patientConsentsReady.ai || !patientConsentsReady.storage) && (
                  <p className="text-[#92400E]">
                    Active AI Screening and Clinical Storage consents are
                    required.{" "}
                    <Link
                      href="/patients/me/consents"
                      className="font-bold text-[#2563EB] underline"
                    >
                      Manage Consents
                    </Link>
                  </p>
                )}
              </div>
            )}

            <form
              onSubmit={handleSubmitAnalysis}
              noValidate
              className="space-y-4"
            >
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Select
                  label="Eye Laterality"
                  name="eyeSide"
                  value={eyeSide}
                  onChange={(e) => setEyeSide(e.target.value as EyeSide)}
                  options={[
                    { value: "Right Eye (OD)", label: "Right Eye (OD)" },
                    { value: "Left Eye (OS)", label: "Left Eye (OS)" },
                    { value: "Bilateral (OU)", label: "Bilateral (OU)" },
                  ]}
                />
                <Select
                  label="CNN-CBAM Model Variant"
                  name="modelVariant"
                  value={modelVariant}
                  onChange={(e) =>
                    setModelVariantOverride(e.target.value as ModelVariant)
                  }
                  options={[
                    {
                      value: "efficientnet_b0",
                      label: "Hybrid EfficientNet-B0 + CBAM",
                    },
                    {
                      value: "densenet121",
                      label: "Hybrid DenseNet121 + CBAM",
                    },
                    { value: "resnet50", label: "Hybrid ResNet50 + CBAM" },
                  ]}
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Select
                  label="Visual & Clinical Top-K"
                  name="topK"
                  value={topK}
                  onChange={(e) => setTopK(e.target.value)}
                  options={[
                    { value: "3", label: "Top 3 References" },
                    { value: "5", label: "Top 5 References" },
                    { value: "10", label: "Top 10 References" },
                  ]}
                />
                <Select
                  label="Visual RAG Grade Filter (Optional)"
                  name="icdrFilter"
                  value={icdrFilter}
                  onChange={(e) => setIcdrFilter(e.target.value)}
                  options={[
                    { value: "ALL", label: "All ICDR Grades" },
                    ...ICDR_STAGES.map((s) => ({
                      value: String(s.grade),
                      label: `Grade ${s.grade}: ${s.shortName}`,
                    })),
                  ]}
                />
              </div>

              <div>
                <label
                  htmlFor="clinicalQuestion"
                  className="block text-xs font-semibold text-[#334155] mb-1.5"
                >
                  Optional Clinical Question (Clinical RAG)
                </label>
                <textarea
                  id="clinicalQuestion"
                  name="clinicalQuestion"
                  rows={2}
                  value={clinicalQuestion}
                  onChange={(e) => {
                    setClinicalQuestion(e.target.value);
                    if (formErrors.clinicalQuestion) {
                      setFormErrors({});
                    }
                  }}
                  placeholder="Optional: e.g. What is the 4-2-1 rule and urgency for severe NPDR? (Leave blank to skip Clinical RAG)"
                  className="w-full rounded-xl border border-[#E2E8F0] bg-white p-3 text-sm text-[#0F172A] placeholder:text-[#64748B] focus:outline-none focus:border-[#2563EB] focus:ring-2 focus:ring-[#2563EB]/15"
                />
                {formErrors.clinicalQuestion && (
                  <p
                    role="alert"
                    className="mt-1 text-xs font-semibold text-[#B91C1C]"
                  >
                    {formErrors.clinicalQuestion}
                  </p>
                )}
              </div>

              <div className="flex flex-col sm:flex-row gap-2.5">
                <Button
                  type="submit"
                  variant="primary"
                  size="lg"
                  fullWidth
                  disabled={!canSubmit}
                >
                  {isBusy ? (
                    <>
                      <Loader2
                        className="h-4 w-4 animate-spin"
                        aria-hidden="true"
                      />
                      {phase === "submitting"
                        ? "Uploading Fundus Scan..."
                        : "Running AI, Grad-CAM & RAG..."}
                    </>
                  ) : (
                    <>
                      <ScanEye className="h-4 w-4" aria-hidden="true" />
                      Analyze Retinal Image
                    </>
                  )}
                </Button>

                {isBusy && (
                  <Button
                    type="button"
                    variant="outline"
                    size="lg"
                    onClick={handleCancel}
                  >
                    Cancel
                  </Button>
                )}
              </div>

              {!selectedFile && (
                <p className="text-xs text-[#475569] text-center">
                  {isSamplePlaceholder
                    ? "Demo SVG previews cannot run AI inference. Upload a real PNG or JPEG retinal scan above."
                    : "Upload a valid retinal fundus image above to enable analysis."}
                </p>
              )}
            </form>
          </Card>

          {(phase === "failed" || phase === "cancelled") && requestError && (
            <Card
              padding="md"
              className={
                phase === "cancelled"
                  ? "border-[#FDE68A] bg-[#FFFBEB]"
                  : "border-[#FECACA] bg-[#FEF2F2]"
              }
            >
              <div
                role="alert"
                className="flex items-start gap-3 text-xs text-[#991B1B]"
              >
                <AlertTriangle
                  className="h-4 w-4 shrink-0 mt-0.5"
                  aria-hidden="true"
                />
                <div className="space-y-1">
                  <p className="font-bold text-sm">
                    {phase === "cancelled"
                      ? "Analysis Cancelled"
                      : "Analysis Request Failed"}
                  </p>
                  <p className="leading-relaxed">{requestError}</p>
                </div>
              </div>
            </Card>
          )}

          {completedResult && targetResultId && (
            <Card padding="md" className="border-[#BFDBFE] bg-[#EFF6FF]/60">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-3 mb-3 border-b border-[#BFDBFE]">
                <div className="flex items-center gap-2">
                  <Sparkles
                    className="h-4 w-4 text-[#2563EB]"
                    aria-hidden="true"
                  />
                  <span className="text-sm font-bold text-[#0F172A]">
                    Backend Analysis{" "}
                    {completedResult.status === "partial"
                      ? "Partially Completed"
                      : "Completed"}
                  </span>
                </div>
                <Badge
                  tone={
                    completedResult.status === "partial" ? "warning" : "success"
                  }
                >
                  {completedResult.scan_ref
                    ? `Persisted (${completedResult.scan_ref})`
                    : "Verified API Output"}
                </Badge>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-xs text-[#475569]">
                    {completedResult.analysis_ref ? (
                      <>
                        Analysis Ref:{" "}
                        <span className="font-mono font-bold text-[#0F172A]">
                          {completedResult.analysis_ref}
                        </span>{" "}
                        •{" "}
                      </>
                    ) : (
                      <>
                        Request ID:{" "}
                        <span className="font-mono font-bold text-[#0F172A]">
                          {completedResult.request_id}
                        </span>{" "}
                        •{" "}
                      </>
                    )}
                    {completedResult.processing_duration_ms.toFixed(0)} ms
                  </p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2">
                    <StageIndicator
                      grade={
                        completedResult.analysis.prediction.predicted_grade
                      }
                      label={
                        completedResult.analysis.prediction.predicted_label
                      }
                      tone={
                        ICDR_STAGES[
                          completedResult.analysis.prediction.predicted_grade
                        ].tone
                      }
                    />
                    <span className="font-mono text-xs font-bold text-[#0F172A]">
                      {completedResult.analysis.prediction.confidence_percentage.toFixed(
                        1
                      )}
                      % confidence
                    </span>
                  </div>
                </div>

                <Button
                  type="button"
                  variant="primary"
                  size="md"
                  onClick={() => router.push(`/analysis/${targetResultId}`)}
                >
                  Open Full Result Page
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
