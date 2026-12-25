"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { usePathname, useRouter } from "next/navigation";
import { ApiClientError, subscribeCsrfToken } from "@/lib/api/client";
import {
  fetchCurrentUser,
  loginWithPassword,
  logoutSession,
  readCsrfCookie,
  refreshAuthSession,
  registerPatientAccount,
} from "@/lib/api/auth";
import { clearRealAnalyses } from "@/lib/real-analysis-store";
import type {
  AuthenticatedUser,
  LoginRequest,
  RegisterPatientRequest,
} from "@/lib/api/types";

export type AuthStatus = "loading" | "authenticated" | "unauthenticated";

export interface AuthContextValue {
  user: AuthenticatedUser | null;
  csrfToken: string | null;
  status: AuthStatus;
  login: (payload: LoginRequest) => Promise<AuthenticatedUser>;
  register: (payload: RegisterPatientRequest) => Promise<AuthenticatedUser>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<AuthenticatedUser | null>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const ROLE_DISPLAY_LABELS: Record<string, string> = {
  super_admin: "Super Admin",
  clinic_admin: "Clinic Admin",
  ophthalmologist: "Ophthalmologist",
  technician: "Technician",
  researcher: "Researcher",
  patient: "Patient",
};

export function formatRoleLabel(role: string | null | undefined): string {
  if (!role) return "Unassigned";
  return ROLE_DISPLAY_LABELS[role] ?? role;
}

async function resolveSessionSnapshot(
  signal?: AbortSignal
): Promise<{
  user: AuthenticatedUser | null;
  csrfToken: string | null;
} | null> {
  try {
    const me = await fetchCurrentUser(signal);
    return { user: me.user, csrfToken: me.csrf_token };
  } catch (err) {
    if (err instanceof ApiClientError && err.code === "request_cancelled") {
      return null;
    }

    if (err instanceof ApiClientError && err.status === 401) {
      // Cross-site deployments (Vercel <-> Hugging Face Spaces) cannot read .hf.space cookies via document.cookie;
      // refreshAuthSession falls back to GET /auth/csrf when readCsrfCookie() returns null.
      const cookieCsrf = readCsrfCookie();
      try {
        const refreshed = await refreshAuthSession(cookieCsrf, signal);
        return { user: refreshed.user, csrfToken: refreshed.csrf_token };
      } catch {
        // Fall through cleanly to unauthenticated state.
      }
    }

    return { user: null, csrfToken: null };
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");

  const hydrateSession = useCallback(async (signal?: AbortSignal) => {
    const snapshot = await resolveSessionSnapshot(signal);
    if (!snapshot) return null;
    setUser(snapshot.user);
    setCsrfToken(snapshot.csrfToken);
    setStatus(snapshot.user ? "authenticated" : "unauthenticated");
    return snapshot.user;
  }, []);

  useEffect(() => {
    return subscribeCsrfToken((nextToken) => {
      setCsrfToken(nextToken);
    });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    resolveSessionSnapshot(controller.signal).then((snapshot) => {
      if (!snapshot) return;
      setUser(snapshot.user);
      setCsrfToken(snapshot.csrfToken);
      setStatus(snapshot.user ? "authenticated" : "unauthenticated");
    });
    return () => controller.abort();
  }, []);

  const login = useCallback(async (payload: LoginRequest) => {
    const res = await loginWithPassword(payload);
    setUser(res.user);
    setCsrfToken(res.csrf_token);
    setStatus("authenticated");
    return res.user;
  }, []);

  const register = useCallback(async (payload: RegisterPatientRequest) => {
    const res = await registerPatientAccount(payload);
    setUser(res.user);
    setCsrfToken(res.csrf_token);
    setStatus("authenticated");
    return res.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutSession(csrfToken);
    } catch {
      // Clear local session state even if network logout fails cleanly.
    } finally {
      clearRealAnalyses();
      setUser(null);
      setCsrfToken(null);
      setStatus("unauthenticated");
    }
  }, [csrfToken]);

  const refreshUser = useCallback(() => hydrateSession(), [hydrateSession]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      csrfToken,
      status,
      login,
      register,
      logout,
      refreshUser,
    }),
    [user, csrfToken, status, login, register, logout, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}

export function useOptionalAuth(): AuthContextValue | null {
  return useContext(AuthContext);
}

/**
 * Protects internal workspace routes against unauthenticated navigation.
 * Enforces real backend session state (never trusts client-side storage).
 */
export function ProtectedDashboardGate({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const { status } = useAuth();

  useEffect(() => {
    if (status === "unauthenticated") {
      const nextTarget =
        pathname && pathname.startsWith("/") ? pathname : "/dashboard";
      router.replace(`/login?next=${encodeURIComponent(nextTarget)}`);
    }
  }, [status, pathname, router]);

  if (status === "loading") {
    return (
      <div
        role="status"
        aria-live="polite"
        className="min-h-screen flex items-center justify-center bg-[#F8FAFC] px-4 text-sm font-semibold text-[#475569]"
      >
        Verifying authenticated session...
      </div>
    );
  }

  if (status === "unauthenticated") {
    return (
      <div
        role="status"
        aria-live="polite"
        className="min-h-screen flex items-center justify-center bg-[#F8FAFC] px-4 text-sm font-semibold text-[#475569]"
      >
        Redirecting to sign in...
      </div>
    );
  }

  return <>{children}</>;
}
