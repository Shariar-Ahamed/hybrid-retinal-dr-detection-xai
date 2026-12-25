import { apiRequestJson } from "@/lib/api/client";
import {
  API_V1_PREFIX,
  buildApiUrl,
  DEFAULT_API_TIMEOUT_MS,
} from "@/lib/api/config";
import type {
  PersistedAnalysisDetailResponse,
  ScanHistoryResponse,
} from "@/lib/api/types";

export interface ScanHistoryQueryParams {
  clinicId?: string;
  status?: string;
  dateFrom?: string;
  dateTo?: string;
  limit?: number;
  offset?: number;
}

function buildQueryString(params: ScanHistoryQueryParams): string {
  const qs = new URLSearchParams();
  if (params.clinicId) qs.set("clinic_id", params.clinicId);
  if (params.status && params.status !== "ALL") qs.set("status", params.status);
  if (params.dateFrom) qs.set("date_from", params.dateFrom);
  if (params.dateTo) qs.set("date_to", params.dateTo);
  if (params.limit !== undefined) qs.set("limit", String(params.limit));
  if (params.offset !== undefined) qs.set("offset", String(params.offset));
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : "";
}

export async function fetchMyScans(
  params: ScanHistoryQueryParams = {},
  signal?: AbortSignal
): Promise<ScanHistoryResponse> {
  const suffix = buildQueryString(params);
  return apiRequestJson<ScanHistoryResponse>(
    `${API_V1_PREFIX}/patients/me/scans${suffix}`,
    {
      method: "GET",
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function fetchPatientScans(
  patientId: string,
  params: ScanHistoryQueryParams = {},
  signal?: AbortSignal
): Promise<ScanHistoryResponse> {
  const suffix = buildQueryString(params);
  return apiRequestJson<ScanHistoryResponse>(
    `${API_V1_PREFIX}/patients/${patientId}/scans${suffix}`,
    {
      method: "GET",
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function fetchAnalysisById(
  analysisId: string,
  signal?: AbortSignal
): Promise<PersistedAnalysisDetailResponse> {
  return apiRequestJson<PersistedAnalysisDetailResponse>(
    `${API_V1_PREFIX}/analysis/${encodeURIComponent(analysisId)}`,
    {
      method: "GET",
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export function buildAuthorizedBinaryUrl(relativePath: string): string {
  return buildApiUrl(relativePath);
}

export interface AdHocReportPdfPayload {
  analysis_id?: string | null;
  patient_name?: string;
  patient_id?: string;
  patient_age?: string;
  patient_gender?: string;
  eye_side?: string;
  symptoms?: string;
  predicted_grade: number;
  grade_name?: string;
  confidence_pct: number;
  clinical_summary?: string;
  citations?: string[];
  risk_score?: number | null;
  risk_tier?: string | null;
  safeguard_notes?: string[];
  original_image_b64?: string | null;
  gradcam_overlay_b64?: string | null;
}

function triggerBlobDownload(blob: Blob, filename: string): void {
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}

export async function downloadPersistedAnalysisPdf(
  analysisId: string,
  filename?: string
): Promise<void> {
  const url = buildApiUrl(
    `${API_V1_PREFIX}/analysis/${encodeURIComponent(analysisId)}/report.pdf`
  );
  const res = await fetch(url, {
    method: "GET",
    credentials: "include",
  });
  if (!res.ok) {
    throw new Error(`PDF download failed (${res.status}).`);
  }
  const blob = await res.blob();
  triggerBlobDownload(blob, filename || `RetinaRAG_Report_${analysisId}.pdf`);
}

export async function downloadAdHocReportPdf(
  payload: AdHocReportPdfPayload,
  filename?: string
): Promise<void> {
  const url = buildApiUrl(`${API_V1_PREFIX}/reports/pdf`);
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`PDF generation failed (${res.status}).`);
  }
  const blob = await res.blob();
  triggerBlobDownload(
    blob,
    filename || `RetinaRAG_Report_${payload.analysis_id || payload.patient_id || "session"}.pdf`
  );
}
