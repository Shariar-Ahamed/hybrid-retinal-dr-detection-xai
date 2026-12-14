import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import LoginPage from "@/app/(public)/login/page";
import { mockPush } from "@/test/setup";
import { assertNoAxeViolations } from "@/test/test-utils";

describe("LoginPage validation, real FastAPI auth & accessibility", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000");
    mockPush.mockClear();
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("validates fields, toggles password visibility, calls POST /api/v1/auth/login, and passes axe", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          authenticated: true,
          csrf_token: "csrf-login-1",
          access_expires_at: "2026-12-13T18:00:00Z",
          user: {
            id: "u-1",
            full_name: "Dr. Ayesha",
            email: "doctor@clinic.org",
            phone: null,
            is_active: true,
            is_verified: true,
            system_role: null,
            roles: ["ophthalmologist"],
            clinic_memberships: [],
            created_at: "2026-12-01T00:00:00Z",
            last_login_at: "2026-12-13T17:00:00Z",
          },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    const { container } = render(<LoginPage />);

    const emailInput = screen.getByLabelText("Work Email");
    const passwordInput = screen.getByLabelText("Password");
    const submitBtn = screen.getByRole("button", { name: "Sign In to Dashboard" });

    // Password visibility toggle
    expect(passwordInput).toHaveAttribute("type", "password");
    await user.click(screen.getByRole("button", { name: "Show password" }));
    expect(passwordInput).toHaveAttribute("type", "text");
    await user.click(screen.getByRole("button", { name: "Hide password" }));
    expect(passwordInput).toHaveAttribute("type", "password");

    // Invalid email error
    await user.type(emailInput, "bad-email");
    await user.click(submitBtn);
    expect(screen.getByRole("alert")).toHaveTextContent(
      /valid clinical email address/i
    );

    // Short password error
    await user.clear(emailInput);
    await user.type(emailInput, "doctor@clinic.org");
    await user.type(passwordInput, "123");
    await user.click(submitBtn);
    expect(screen.getByRole("alert")).toHaveTextContent(
      /at least 6 characters/i
    );

    // Valid submit hits backend with credentials: "include"
    await user.clear(passwordInput);
    await user.type(passwordInput, "ValidPass123");
    await user.click(submitBtn);

    await waitFor(() => expect(mockPush).toHaveBeenCalledWith("/dashboard"));
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://localhost:8000/api/v1/auth/login");
    expect(init.credentials).toBe("include");
    expect(JSON.parse(String(init.body))).toEqual({
      email: "doctor@clinic.org",
      password: "ValidPass123",
      remember_me: true,
    });

    await assertNoAxeViolations(container);
  });

  it("displays backend authentication error alert without navigating on 401", async () => {
    const user = userEvent.setup();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            detail: {
              code: "invalid_credentials",
              message: "Invalid email or password.",
            },
          }),
          { status: 401, headers: { "Content-Type": "application/json" } }
        )
      )
    );

    render(<LoginPage />);
    await user.type(screen.getByLabelText("Work Email"), "wrong@clinic.org");
    await user.type(screen.getByLabelText("Password"), "WrongPass123");
    await user.click(
      screen.getByRole("button", { name: "Sign In to Dashboard" })
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid email or password."
    );
    expect(mockPush).not.toHaveBeenCalled();
  });
});
