export class ApiConfigurationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ApiConfigurationError";
  }
}

export const API_V1_PREFIX = "/api/v1";
export const DEFAULT_API_TIMEOUT_MS = 30_000;
export const ANALYSIS_API_TIMEOUT_MS = 120_000;

/**
 * Resolve and validate `NEXT_PUBLIC_API_BASE_URL` without hardcoding fallback URLs.
 */
export function getApiBaseUrl(): string {
  const raw = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (!raw) {
    throw new ApiConfigurationError(
      "API base URL is not configured. Set NEXT_PUBLIC_API_BASE_URL (for example in frontend/.env.local) and restart the frontend server."
    );
  }

  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    throw new ApiConfigurationError(
      `Invalid NEXT_PUBLIC_API_BASE_URL value "${raw}". Expected a valid http:// or https:// URL.`
    );
  }

  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new ApiConfigurationError(
      `Unsupported NEXT_PUBLIC_API_BASE_URL protocol "${parsed.protocol}". Expected http: or https:.`
    );
  }

  return raw.replace(/\/+$/, "");
}

export function buildApiUrl(path: string): string {
  const base = getApiBaseUrl();
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  if (typeof window !== "undefined") {
    const currentOrigin = window.location?.origin;
    // Hugging Face's edge proxy intercepts OPTIONS preflights and omits
    // Access-Control-Allow-Credentials, causing browsers to reject credentialed
    // cross-origin requests. Route /api/v1/* through Next.js same-origin rewrites.
    if (
      normalizedPath.startsWith(`${API_V1_PREFIX}/`) &&
      currentOrigin &&
      currentOrigin.startsWith("http") &&
      base !== currentOrigin &&
      base.includes(".hf.space")
    ) {
      return normalizedPath;
    }
  }
  return `${base}${normalizedPath}`;
}
