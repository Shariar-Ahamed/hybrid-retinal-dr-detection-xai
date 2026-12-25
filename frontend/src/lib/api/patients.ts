import { CSRF_HEADER_NAME, resolveCsrfToken } from "@/lib/api/auth";
import { apiRequestJson } from "@/lib/api/client";
import { API_V1_PREFIX, DEFAULT_API_TIMEOUT_MS } from "@/lib/api/config";
import type {
  ClinicPatientAssociationCreatePayload,
  ClinicPatientDetailResponse,
  ClinicPatientDirectoryResponse,
  ConsentGrantPayload,
  ConsentRecordResponse,
  ConsentWithdrawPayload,
  MedicalHistoryPayload,
  MedicalHistoryResponse,
  PatientClinicAssociationSummary,
  PatientConsentHistoryResponse,
  PatientProfileCreatePayload,
  PatientProfileResponse,
  PatientProfileUpdatePayload,
} from "@/lib/api/types";

export async function fetchMyPatientProfile(
  signal?: AbortSignal
): Promise<PatientProfileResponse> {
  return apiRequestJson<PatientProfileResponse>(
    `${API_V1_PREFIX}/patients/me/profile`,
    {
      method: "GET",
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function createMyPatientProfile(
  payload: PatientProfileCreatePayload,
  csrfToken?: string | null,
  signal?: AbortSignal
): Promise<PatientProfileResponse> {
  const csrf = await resolveCsrfToken(csrfToken, signal);
  return apiRequestJson<PatientProfileResponse>(
    `${API_V1_PREFIX}/patients/me/profile`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        [CSRF_HEADER_NAME]: csrf,
      },
      body: JSON.stringify(payload),
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function updateMyPatientProfile(
  payload: PatientProfileUpdatePayload,
  csrfToken?: string | null,
  signal?: AbortSignal
): Promise<PatientProfileResponse> {
  const csrf = await resolveCsrfToken(csrfToken, signal);
  return apiRequestJson<PatientProfileResponse>(
    `${API_V1_PREFIX}/patients/me/profile`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        [CSRF_HEADER_NAME]: csrf,
      },
      body: JSON.stringify(payload),
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function fetchMyMedicalHistory(
  signal?: AbortSignal
): Promise<MedicalHistoryResponse[]> {
  return apiRequestJson<MedicalHistoryResponse[]>(
    `${API_V1_PREFIX}/patients/me/medical-history`,
    {
      method: "GET",
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function createMyMedicalHistory(
  payload: MedicalHistoryPayload,
  csrfToken?: string | null,
  signal?: AbortSignal
): Promise<MedicalHistoryResponse> {
  const csrf = await resolveCsrfToken(csrfToken, signal);
  return apiRequestJson<MedicalHistoryResponse>(
    `${API_V1_PREFIX}/patients/me/medical-history`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        [CSRF_HEADER_NAME]: csrf,
      },
      body: JSON.stringify(payload),
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function updateMyMedicalHistory(
  entryId: string,
  payload: MedicalHistoryPayload,
  csrfToken?: string | null,
  signal?: AbortSignal
): Promise<MedicalHistoryResponse> {
  const csrf = await resolveCsrfToken(csrfToken, signal);
  return apiRequestJson<MedicalHistoryResponse>(
    `${API_V1_PREFIX}/patients/me/medical-history/${entryId}`,
    {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        [CSRF_HEADER_NAME]: csrf,
      },
      body: JSON.stringify(payload),
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function fetchMyConsents(
  signal?: AbortSignal
): Promise<PatientConsentHistoryResponse> {
  return apiRequestJson<PatientConsentHistoryResponse>(
    `${API_V1_PREFIX}/patients/me/consents`,
    {
      method: "GET",
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function grantMyConsent(
  payload: ConsentGrantPayload,
  csrfToken?: string | null,
  signal?: AbortSignal
): Promise<ConsentRecordResponse> {
  const csrf = await resolveCsrfToken(csrfToken, signal);
  return apiRequestJson<ConsentRecordResponse>(
    `${API_V1_PREFIX}/patients/me/consents`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        [CSRF_HEADER_NAME]: csrf,
      },
      body: JSON.stringify(payload),
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function withdrawMyConsent(
  consentId: string,
  payload: ConsentWithdrawPayload,
  csrfToken?: string | null,
  signal?: AbortSignal
): Promise<ConsentRecordResponse> {
  const csrf = await resolveCsrfToken(csrfToken, signal);
  return apiRequestJson<ConsentRecordResponse>(
    `${API_V1_PREFIX}/patients/me/consents/${consentId}/withdraw`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        [CSRF_HEADER_NAME]: csrf,
      },
      body: JSON.stringify(payload),
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function fetchClinicPatients(
  clinicId: string,
  signal?: AbortSignal
): Promise<ClinicPatientDirectoryResponse> {
  return apiRequestJson<ClinicPatientDirectoryResponse>(
    `${API_V1_PREFIX}/patients/clinic/${clinicId}`,
    {
      method: "GET",
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function enrollClinicPatient(
  clinicId: string,
  payload: ClinicPatientAssociationCreatePayload,
  csrfToken?: string | null,
  signal?: AbortSignal
): Promise<PatientClinicAssociationSummary> {
  const csrf = await resolveCsrfToken(csrfToken, signal);
  return apiRequestJson<PatientClinicAssociationSummary>(
    `${API_V1_PREFIX}/patients/clinic/${clinicId}/associations`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        [CSRF_HEADER_NAME]: csrf,
      },
      body: JSON.stringify(payload),
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function fetchClinicPatientDetail(
  clinicId: string,
  patientId: string,
  signal?: AbortSignal
): Promise<ClinicPatientDetailResponse> {
  return apiRequestJson<ClinicPatientDetailResponse>(
    `${API_V1_PREFIX}/patients/clinic/${clinicId}/patients/${patientId}`,
    {
      method: "GET",
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}

export async function recordClinicianMedicalHistory(
  clinicId: string,
  patientId: string,
  payload: MedicalHistoryPayload,
  csrfToken?: string | null,
  signal?: AbortSignal
): Promise<MedicalHistoryResponse> {
  const csrf = await resolveCsrfToken(csrfToken, signal);
  return apiRequestJson<MedicalHistoryResponse>(
    `${API_V1_PREFIX}/patients/clinic/${clinicId}/patients/${patientId}/medical-history`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        [CSRF_HEADER_NAME]: csrf,
      },
      body: JSON.stringify(payload),
      credentials: "include",
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}
