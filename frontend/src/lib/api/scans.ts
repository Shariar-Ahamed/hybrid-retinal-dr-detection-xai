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
