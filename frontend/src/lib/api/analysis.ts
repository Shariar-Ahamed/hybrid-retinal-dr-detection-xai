import { CSRF_HEADER_NAME, resolveCsrfToken } from "@/lib/api/auth";
import { ApiClientError, apiRequestJson } from "@/lib/api/client";
import {
  ANALYSIS_API_TIMEOUT_MS,
  API_V1_PREFIX,
  DEFAULT_API_TIMEOUT_MS,
} from "@/lib/api/config";
import type {
  ClinicalRagQueryRequest,
  ClinicalRagQueryResponse,
  HealthResponse,
  UnifiedAnalysisResponse,
  UnifiedAnalysisSubmitParams,
} from "@/lib/api/types";

function assertValidUnifiedResponse(
  payload: UnifiedAnalysisResponse
): UnifiedAnalysisResponse {
  if (
    !payload.request_id ||
    (payload.status !== "completed" && payload.status !== "partial") ||
    !payload.analysis ||
    !payload.analysis.prediction ||
    !Array.isArray(payload.analysis.prediction.probabilities) ||
    payload.analysis.prediction.probabilities.length !== 5 ||
    !payload.analysis.explainability ||
    !payload.analysis.visual_retrieval ||
    !payload.analysis.clinical_evidence
  ) {
    throw new ApiClientError({
      code: "malformed_response",
      status: 200,
      message:
        "Backend returned an incomplete unified analysis payload; refusing to fabricate missing fields.",
    });
  }
  return payload;
}

export async function fetchBackendHealth(
  signal?: AbortSignal
): Promise<HealthResponse> {
  return apiRequestJson<HealthResponse>(`${API_V1_PREFIX}/health`, {
    method: "GET",
    timeoutMs: DEFAULT_API_TIMEOUT_MS,
    signal,
  });
}

export function buildUnifiedAnalysisFormData(
  params: UnifiedAnalysisSubmitParams
): FormData {
  const formData = new FormData();
  formData.append("file", params.file, params.file.name);

  const trimmedQuestion = params.clinicalQuestion?.trim();
  if (trimmedQuestion) {
    formData.append("clinical_question", trimmedQuestion);
  }

  if (params.topK !== undefined) {
    formData.append("top_k", String(params.topK));
  }

  if (params.icdrGrade !== undefined && params.icdrGrade !== null) {
    formData.append("icdr_grade", String(params.icdrGrade));
  }

  if (params.modelVariant) {
    formData.append("model_variant", params.modelVariant);
  }

  formData.append(
    "use_ben_graham",
    params.useBenGraham === false ? "false" : "true"
  );
  formData.append(
    "include_gradcam",
    params.includeGradcam === false ? "false" : "true"
  );

  if (params.overlayOpacity !== undefined) {
    formData.append("overlay_opacity", String(params.overlayOpacity));
  }

  if (params.patientId) {
    formData.append("patient_id", params.patientId);
  }
  if (params.clinicId) {
    formData.append("clinic_id", params.clinicId);
  }
  if (params.eyeSide) {
    formData.append("eye_side", params.eyeSide);
  }
  if (params.persistScan) {
    formData.append("persist_scan", "true");
  }
  if (params.idempotencyKey) {
    formData.append("idempotency_key", params.idempotencyKey);
  }

  return formData;
}

export async function submitUnifiedAnalysis(
  params: UnifiedAnalysisSubmitParams,
  signal?: AbortSignal
): Promise<UnifiedAnalysisResponse> {
  const formData = buildUnifiedAnalysisFormData(params);
  const shouldAuthenticate = Boolean(
    params.persistScan || params.patientId || params.clinicId
  );

  const headers: Record<string, string> | undefined = shouldAuthenticate
    ? { [CSRF_HEADER_NAME]: await resolveCsrfToken(params.csrfToken, signal) }
    : undefined;

  // Note: Do NOT manually set Content-Type for FormData so the browser supplies the boundary.
  const payload = await apiRequestJson<UnifiedAnalysisResponse>(
    `${API_V1_PREFIX}/analysis`,
    {
      method: "POST",
      body: formData,
      ...(headers ? { headers } : {}),
      ...(shouldAuthenticate ? { credentials: "include" as const } : {}),
      timeoutMs: ANALYSIS_API_TIMEOUT_MS,
      signal,
    }
  );
  return assertValidUnifiedResponse(payload);
}

export async function queryClinicalRag(
  requestBody: ClinicalRagQueryRequest,
  signal?: AbortSignal
): Promise<ClinicalRagQueryResponse> {
  return apiRequestJson<ClinicalRagQueryResponse>(
    `${API_V1_PREFIX}/clinical-rag/query`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(requestBody),
      timeoutMs: DEFAULT_API_TIMEOUT_MS,
      signal,
    }
  );
}
