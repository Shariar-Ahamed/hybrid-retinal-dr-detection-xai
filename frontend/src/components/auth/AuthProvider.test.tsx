import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  AuthProvider,
  ProtectedDashboardGate,
} from "@/components/auth/AuthProvider";
import { Topbar } from "@/components/layout/Topbar";

const { mockReplace, mockPush } = vi.hoisted(() => ({
  mockReplace: vi.fn(),
  mockPush: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: mockPush,
    replace: mockReplace,
    prefetch: vi.fn(),
    back: vi.fn(),
  }),
  usePathname: () => "/dashboard",
  useParams: () => ({}),
}));

const MOCK_USER = {
  id: "user-123",
  full_name: "Dr. Karim Uddin",
  email: "karim@retina.org",
  phone: null,
  is_active: true,
  is_verified: true,
  system_role: null,
  roles: ["ophthalmologist"],
  clinic_memberships: [],
  created_at: "2026-12-01T00:00:00Z",
  last_login_at: "2026-12-13T16:00:00Z",
};

describe("AuthProvider session hydration, route protection, refresh, and logout", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000");
    mockReplace.mockReset();
    mockPush.mockReset();
    document.cookie = "predictrx_csrf_token=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("redirects unauthenticated users away from protected routes to /login", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            detail: { code: "authentication_required", message: "Not signed in." },
          }),
          { status: 401, headers: { "Content-Type": "application/json" } }
        )
      )
    );

    render(
      <AuthProvider>
        <ProtectedDashboardGate>
          <div>Protected Clinical Content</div>
        </ProtectedDashboardGate>
      </AuthProvider>
    );

    await waitFor(() =>
      expect(mockReplace).toHaveBeenCalledWith("/login?next=%2Fdashboard")
    );
    expect(
      screen.queryByText("Protected Clinical Content")
    ).not.toBeInTheDocument();
  });

  it("restores session via /refresh when /me returns 401 and CSRF cookie exists, then logs out", async () => {
    const user = userEvent.setup();
    document.cookie = "predictrx_csrf_token=csrf-from-cookie-123; path=/";

    const fetchMock = vi.fn<
      (url: RequestInfo | URL, init?: RequestInit) => Promise<Response>
    >((url) => {
      const target = String(url);
      if (target.endsWith("/api/v1/auth/me")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              detail: { code: "access_token_expired", message: "Expired" },
            }),
            { status: 401, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      if (target.endsWith("/api/v1/auth/refresh")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              authenticated: true,
              csrf_token: "csrf-rotated-456",
              access_expires_at: "2026-12-13T18:00:00Z",
              user: MOCK_USER,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({ authenticated: false, message: "Signed out cleanly." }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      );
      }
    );
    vi.stubGlobal("fetch", fetchMock);

    render(
      <AuthProvider>
        <ProtectedDashboardGate>
          <Topbar onOpenMobileMenu={() => {}} />
          <div>Protected Clinical Content</div>
        </ProtectedDashboardGate>
      </AuthProvider>
    );

    expect(
      await screen.findByText("Protected Clinical Content")
    ).toBeInTheDocument();
    expect(screen.getByText("Ophthalmologist")).toBeInTheDocument();

    const refreshCall = fetchMock.mock.calls.find(([u]) =>
      String(u).endsWith("/api/v1/auth/refresh")
    );
    expect(refreshCall).toBeDefined();
    expect(refreshCall?.[1]?.headers).toEqual({
      "X-CSRF-Token": "csrf-from-cookie-123",
    });

    // Open user menu and trigger real logout
    await user.click(screen.getByRole("button", { name: /Dr\. profile menu/i }));
    expect(screen.getByText("Dr. Karim Uddin")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Sign Out" }));

    await waitFor(() => expect(mockPush).toHaveBeenCalledWith("/login"));
    const logoutCall = fetchMock.mock.calls.find(([u]) =>
      String(u).endsWith("/api/v1/auth/logout")
    );
    expect(logoutCall).toBeDefined();
    expect(logoutCall?.[1]?.headers).toEqual({
      "X-CSRF-Token": "csrf-rotated-456",
    });
    expect(logoutCall?.[1]?.credentials).toBe("include");
  });
});
