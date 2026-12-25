import {
  API_V1_PREFIX,
  ApiConfigurationError,
  buildApiUrl,
  DEFAULT_API_TIMEOUT_MS,
} from "@/lib/api/config";
import type {
  BackendStructuredErrorBody,
  ValidationSummary,
} from "@/lib/api/types";

export class ApiClientError extends Error {
  readonly code: string;
  readonly status: number;
  readonly validation: ValidationSummary | null;
  readonly isNetworkError: boolean;
  readonly isTimeout: boolean;
  readonly isConfigError: boolean;

  constructor(options: {
    message: string;
    code: string;
    status?: number;
    validation?: ValidationSummary | null;
    isNetworkError?: boolean;
    isTimeout?: boolean;
    isConfigError?: boolean;
  }) {
    super(options.message);
    this.name = "ApiClientError";
    this.code = options.code;
    this.status = options.status ?? 0;
    this.validation = options.validation ?? null;
    this.isNetworkError = Boolean(options.isNetworkError);
    this.isTimeout = Boolean(options.isTimeout);
    this.isConfigError = Boolean(options.isConfigError);
  }
}

const ERROR_CODE_MESSAGES: Record<string, string> = {
  unsupported_format:
    "Unsupported file format. Upload a PNG, JPG, JPEG, BMP, TIFF, or WEBP retinal image.",
  empty_upload: "The uploaded file is empty. Please choose a valid retinal image.",
  payload_too_large:
    "Uploaded file exceeds the backend size limit (20 MB max). Please choose a smaller image.",
  invalid_image:
    "The image file is corrupted or unreadable. Please upload a valid retinal fundus image.",
  validation_low_quality:
    "Image rejected by backend quality check (low contrast, dark/underexposed, or blurry focus).",
  validation_ood:
    "Out-of-distribution image rejected: color spectrum or structure does not match a retinal fundus scan.",
  invalid_dimensions:
    "Image dimensions are too small for retinal analysis (minimum 32x32 pixels required).",
  model_not_ready:
    "Trained AI model checkpoint is unavailable on the backend. Clinical predictions are disabled.",
  model_load_failed:
    "Trained AI model weights failed integrity loading on the backend. Predictions are disabled.",
  unsupported_model_variant: "The requested model architecture variant is unsupported.",
  invalid_clinical_question:
    "When provided, the clinical question must contain between 3 and 1000 non-whitespace characters.",
  unsupported_filter: "The selected ICDR grade filter is out of range (expected 0 to 4).",
  clinical_rag_unavailable:
    "The Clinical RAG guideline index is currently unavailable on the backend.",
  invalid_credentials: "Invalid email or password.",
  account_disabled:
    "This account is currently disabled. Contact an administrator.",
  email_already_registered: "An account with this email address already exists.",
  csrf_validation_failed:
    "Security token check failed (CSRF). Please refresh and try again.",
  authentication_required: "Please sign in to access this workspace.",
  access_token_expired: "Your access session expired. Refreshing or signing in is required.",
  invalid_access_token: "Your authentication session is invalid. Please sign in again.",
  invalid_refresh_session: "Your session expired or was signed out. Please sign in again.",
  insufficient_permissions: "You do not have permission to perform this action.",
  clinic_access_denied: "You do not have active membership in the requested clinic.",
  database_unavailable:
    "Authentication database is not configured or reachable on the backend.",
  database_error: "Backend database service is temporarily unavailable.",
  patient_role_required: "Patient self-service actions require a Patient account.",
  patient_profile_not_found: "Patient profile has not been completed yet.",
  patient_profile_already_exists: "A patient profile already exists for this account.",
  clinician_record_immutable_by_patient:
    "Clinician-verified medical history entries cannot be modified by patients.",
  consent_already_withdrawn: "This consent record has already been withdrawn.",
  association_already_active:
    "This patient already has an active association with the selected clinic.",
  patient_not_in_clinic:
    "Patient record not found within the authorized clinic.",
  patient_not_found: "Specified patient profile could not be found.",
  consent_required_ai_screening:
    "Active AI Retinal Screening consent is required before running screening.",
  consent_required_clinical_storage:
    "Active Clinical Record Storage consent is required before persisting scan results.",
  screening_upload_forbidden:
    "Your current account role is not permitted to submit persistent retinal scans.",
  patient_ownership_denied:
    "Patients may only submit screening scans for their own profile.",
  scan_access_forbidden:
    "You do not have clinic or ownership permission to view this scan.",
  idempotency_conflict:
    "Duplicate idempotency key used for a different retinal image.",
  analysis_not_found: "Persisted analysis record could not be found.",
  scan_not_found: "Persisted retinal scan could not be found.",
};

function mapBackendError(
  status: number,
  body: BackendStructuredErrorBody | null
): ApiClientError {
  if (body?.detail && typeof body.detail === "object" && !Array.isArray(body.detail)) {
    const code = body.detail.code || `http_${status}`;
    const safeMessage =
      body.detail.message?.trim() ||
      ERROR_CODE_MESSAGES[code] ||
      "Backend request failed.";
    return new ApiClientError({
      code,
      status,
      message: safeMessage,
      validation: body.detail.validation ?? null,
    });
  }

  if (Array.isArray(body?.detail) && body.detail.length > 0) {
    const firstMsg = body.detail[0]?.msg || "Request validation failed.";
    return new ApiClientError({
      code: "validation_error",
      status,
      message: firstMsg,
    });
  }

  if (typeof body?.detail === "string" && body.detail.trim()) {
    return new ApiClientError({
      code: `http_${status}`,
      status,
      message: body.detail.trim(),
    });
  }

  return new ApiClientError({
    code: `http_${status}`,
    status,
    message:
      status >= 500
        ? "An unexpected backend error occurred while processing the request."
        : `Request failed with HTTP status ${status}.`,
  });
}

async function safeParseJson<T>(response: Response): Promise<T | null> {
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text) as T;
  } catch {
    return null;
  }
}

export interface ApiFetchOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: BodyInit;
  headers?: Record<string, string>;
  credentials?: RequestCredentials;
  timeoutMs?: number;
  signal?: AbortSignal;
  _skipAuthRefresh?: boolean;
  _skipCsrfRetry?: boolean;
}

const CSRF_COOKIE_KEY = "predictrx_csrf_token";
const CSRF_HEADER_KEY = "X-CSRF-Token";
let inFlightRefreshPromise: Promise<{ ok: boolean; csrfToken: string | null }> | null =
  null;
const csrfListeners = new Set<(token: string) => void>();

export function subscribeCsrfToken(listener: (token: string) => void): () => void {
  csrfListeners.add(listener);
  return () => {
    csrfListeners.delete(listener);
  };
}

function notifyCsrfTokenListeners(token: string | null): void {
  if (!token) return;
  for (const listener of csrfListeners) {
    listener(token);
  }
}

function readClientCsrfCookie(): string | null {
  if (typeof document === "undefined" || !document.cookie) return null;
  const target = `${CSRF_COOKIE_KEY}=`;
  for (const part of document.cookie.split(";")) {
    const trimmed = part.trim();
    if (trimmed.startsWith(target)) {
      const val = trimmed.slice(target.length).trim();
      return val ? decodeURIComponent(val) : null;
    }
  }
  return null;
}

function withUpdatedCsrfHeader(
  headers: Record<string, string> | undefined,
  newToken: string | null,
  forceSet: boolean
): Record<string, string> | undefined {
  if (!newToken) return headers;
  const hadCsrf = Boolean(
    headers && Object.keys(headers).some((k) => k.toLowerCase() === "x-csrf-token")
  );
  if (!hadCsrf && !forceSet) return headers;
  const next: Record<string, string> = {};
  if (headers) {
    for (const [k, v] of Object.entries(headers)) {
      if (k.toLowerCase() !== "x-csrf-token") {
        next[k] = v;
      }
    }
  }
  next[CSRF_HEADER_KEY] = newToken;
  return next;
}

async function fetchLiveCsrfToken(): Promise<string | null> {
  const fromCookie = readClientCsrfCookie();
  if (fromCookie) {
    notifyCsrfTokenListeners(fromCookie);
    return fromCookie;
  }
  try {
    const csrfRes = await fetch(buildApiUrl(`${API_V1_PREFIX}/auth/csrf`), {
      method: "GET",
      credentials: "include",
    });
    if (!csrfRes.ok) {
      return null;
    }
    const csrfBody = await safeParseJson<{ csrf_token?: string }>(csrfRes);
    const token = csrfBody?.csrf_token?.trim() || null;
    notifyCsrfTokenListeners(token);
    return token;
  } catch {
    return null;
  }
}

async function refreshSessionSingleFlight(): Promise<{
  ok: boolean;
  csrfToken: string | null;
}> {
  if (inFlightRefreshPromise) {
    return inFlightRefreshPromise;
  }

  inFlightRefreshPromise = (async () => {
    try {
      const csrfToken = await fetchLiveCsrfToken();
      if (!csrfToken) {
        return { ok: false, csrfToken: null };
      }

      const refreshRes = await fetch(
        buildApiUrl(`${API_V1_PREFIX}/auth/refresh`),
        {
          method: "POST",
          credentials: "include",
          headers: { [CSRF_HEADER_KEY]: csrfToken },
        }
      );
      if (!refreshRes.ok) {
        return { ok: false, csrfToken: null };
      }
      const refreshBody = await safeParseJson<{ csrf_token?: string }>(refreshRes);
      const rotated =
        refreshBody?.csrf_token?.trim() || readClientCsrfCookie() || csrfToken;
      notifyCsrfTokenListeners(rotated);
      return { ok: true, csrfToken: rotated };
    } catch {
      return { ok: false, csrfToken: null };
    } finally {
      inFlightRefreshPromise = null;
    }
  })();

  return inFlightRefreshPromise;
}

export async function apiRequestJson<T>(
  path: string,
  options: ApiFetchOptions = {}
): Promise<T> {
  let targetUrl: string;
  try {
    targetUrl = buildApiUrl(path);
  } catch (err) {
    if (err instanceof ApiConfigurationError) {
      throw new ApiClientError({
        code: "configuration_error",
        status: 0,
        message: err.message,
        isConfigError: true,
      });
    }
    throw err;
  }

  const controller = new AbortController();
  const timeoutMs = options.timeoutMs ?? DEFAULT_API_TIMEOUT_MS;
  let timedOut = false;

  const timer = globalThis.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const onExternalAbort = () => controller.abort();
  if (options.signal) {
    if (options.signal.aborted) {
      globalThis.clearTimeout(timer);
      throw new ApiClientError({
        code: "request_cancelled",
        status: 0,
        message: "Analysis request was cancelled.",
      });
    }
    options.signal.addEventListener("abort", onExternalAbort, { once: true });
  }

  try {
    const response = await fetch(targetUrl, {
      method: options.method ?? "GET",
      body: options.body,
      headers: options.headers,
      ...(options.credentials ? { credentials: options.credentials } : {}),
      signal: controller.signal,
    });

    if (!response.ok) {
      const errBody = await safeParseJson<BackendStructuredErrorBody>(response);
      const mapped = mapBackendError(response.status, errBody);
      const normalizedPath = path.startsWith("/") ? path : `/${path}`;
      const canRefresh =
        !options._skipAuthRefresh &&
        options.credentials === "include" &&
        response.status === 401 &&
        !normalizedPath.startsWith(`${API_V1_PREFIX}/auth/`) &&
        (mapped.code === "authentication_required" ||
          mapped.code === "access_token_expired");

      if (canRefresh) {
        globalThis.clearTimeout(timer);
        if (options.signal) {
          options.signal.removeEventListener("abort", onExternalAbort);
        }
        const refreshResult = await refreshSessionSingleFlight();
        if (refreshResult.ok) {
          const nextHeaders = withUpdatedCsrfHeader(
            options.headers,
            refreshResult.csrfToken,
            false
          );
          return apiRequestJson<T>(path, {
            ...options,
            headers: nextHeaders,
            _skipAuthRefresh: true,
          });
        }
      }

      const canRetryCsrf =
        !options._skipCsrfRetry &&
        options.credentials === "include" &&
        response.status === 403 &&
        mapped.code === "csrf_validation_failed";

      if (canRetryCsrf) {
        globalThis.clearTimeout(timer);
        if (options.signal) {
          options.signal.removeEventListener("abort", onExternalAbort);
        }
        const freshCsrf = await fetchLiveCsrfToken();
        if (freshCsrf) {
          const nextHeaders = withUpdatedCsrfHeader(
            options.headers,
            freshCsrf,
            true
          );
          return apiRequestJson<T>(path, {
            ...options,
            headers: nextHeaders,
            _skipCsrfRetry: true,
          });
        }
      }

      throw mapped;
    }

    const parsed = await safeParseJson<T>(response);
    if (parsed === null || typeof parsed !== "object") {
      throw new ApiClientError({
        code: "malformed_response",
        status: response.status,
        message: "Backend returned a malformed or non-JSON response payload.",
      });
    }
    return parsed;
  } catch (err) {
    if (err instanceof ApiClientError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === "AbortError") {
      if (timedOut) {
        throw new ApiClientError({
          code: "request_timeout",
          status: 0,
          message:
            "The backend request timed out. Large fundus scans on CPU can take longer; please retry.",
          isTimeout: true,
        });
      }
      throw new ApiClientError({
        code: "request_cancelled",
        status: 0,
        message: "Analysis request was cancelled.",
      });
    }
    throw new ApiClientError({
      code: "network_error",
      status: 0,
      message:
        "Unable to reach the FastAPI backend. Ensure the server is running and NEXT_PUBLIC_API_BASE_URL is reachable.",
      isNetworkError: true,
    });
  } finally {
    globalThis.clearTimeout(timer);
    if (options.signal) {
      options.signal.removeEventListener("abort", onExternalAbort);
    }
  }
}
