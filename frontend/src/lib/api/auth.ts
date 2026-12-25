import { API_V1_PREFIX, DEFAULT_API_TIMEOUT_MS } from "@/lib/api/config";
import { apiRequestJson } from "@/lib/api/client";
import type {
  AuthSessionResponse,
  CsrfTokenResponse,
  CurrentUserMeResponse,
  LoginRequest,
  LogoutResponse,
  RegisterPatientRequest,
} from "@/lib/api/types";

export const CSRF_COOKIE_NAME = "predictrx_csrf_token";
export const CSRF_HEADER_NAME = "X-CSRF-Token";

/**
 * Read the non-HttpOnly double-submit CSRF cookie when same-site with FastAPI.
 */
export function readCsrfCookie(): string | null {
  if (typeof document === "undefined" || !document.cookie) return null;
  const target = `${CSRF_COOKIE_NAME}=`;
  const parts = document.cookie.split(";");
  for (const part of parts) {
    const trimmed = part.trim();
    if (trimmed.startsWith(target)) {
      const val = trimmed.slice(target.length).trim();
      return val ? decodeURIComponent(val) : null;
    }
  }
  return null;
}

export async function fetchCsrfToken(
  signal?: AbortSignal
): Promise<CsrfTokenResponse> {
  return apiRequestJson<CsrfTokenResponse>(`${API_V1_PREFIX}/auth/csrf`, {
    method: "GET",
    credentials: "include",
    timeoutMs: DEFAULT_API_TIMEOUT_MS,
    signal,
  });
}

export async function registerPatientAccount(
  payload: RegisterPatientRequest,
  signal?: AbortSignal
): Promise<AuthSessionResponse> {
  return apiRequestJson<AuthSessionResponse>(`${API_V1_PREFIX}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    credentials: "include",
    timeoutMs: DEFAULT_API_TIMEOUT_MS,
    signal,
  });
}

export async function loginWithPassword(
  payload: LoginRequest,
  signal?: AbortSignal
): Promise<AuthSessionResponse> {
  return apiRequestJson<AuthSessionResponse>(`${API_V1_PREFIX}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    credentials: "include",
    timeoutMs: DEFAULT_API_TIMEOUT_MS,
    signal,
  });
}

export async function fetchCurrentUser(
  signal?: AbortSignal
): Promise<CurrentUserMeResponse> {
  return apiRequestJson<CurrentUserMeResponse>(`${API_V1_PREFIX}/auth/me`, {
    method: "GET",
    credentials: "include",
    timeoutMs: DEFAULT_API_TIMEOUT_MS,
    signal,
  });
}

export async function resolveCsrfToken(
  explicitToken?: string | null,
  signal?: AbortSignal
): Promise<string> {
  const fromArg = explicitToken?.trim();
  if (fromArg) return fromArg;

  const fromCookie = readCsrfCookie();
  if (fromCookie) return fromCookie;

  const fetched = await fetchCsrfToken(signal);
  return fetched.csrf_token;
}

export async function refreshAuthSession(
  csrfToken?: string | null,
  signal?: AbortSignal
): Promise<AuthSessionResponse> {
  const token = await resolveCsrfToken(csrfToken, signal);
  return apiRequestJson<AuthSessionResponse>(`${API_V1_PREFIX}/auth/refresh`, {
    method: "POST",
    headers: { [CSRF_HEADER_NAME]: token },
    credentials: "include",
    timeoutMs: DEFAULT_API_TIMEOUT_MS,
    signal,
  });
}

export async function logoutSession(
  csrfToken?: string | null,
  signal?: AbortSignal
): Promise<LogoutResponse> {
  const token = await resolveCsrfToken(csrfToken, signal);
  return apiRequestJson<LogoutResponse>(`${API_V1_PREFIX}/auth/logout`, {
    method: "POST",
    headers: { [CSRF_HEADER_NAME]: token },
    credentials: "include",
    timeoutMs: DEFAULT_API_TIMEOUT_MS,
    signal,
  });
}
