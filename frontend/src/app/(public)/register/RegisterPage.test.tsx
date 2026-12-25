import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import RegisterPage from "@/app/(public)/register/page";
import { mockPush } from "@/test/setup";
import { assertNoAxeViolations } from "@/test/test-utils";

describe("RegisterPage validation, real Patient registration & accessibility", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000");
    mockPush.mockClear();
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("validates fields, submits Patient payload to POST /api/v1/auth/register, and passes axe", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          authenticated: true,
          csrf_token: "csrf-reg-1",
          access_expires_at: "2026-12-13T18:00:00Z",
          user: {
            id: "u-pat-1",
            full_name: "Test Patient",
            email: "test@clinic.org",
            phone: null,
            is_active: true,
            is_verified: false,
            system_role: "patient",
            roles: ["patient"],
            clinic_memberships: [],
            created_at: "2026-12-13T17:00:00Z",
            last_login_at: "2026-12-13T17:00:00Z",
          },
        }),
        { status: 201, headers: { "Content-Type": "application/json" } }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    const { container } = render(<RegisterPage />);

    const nameInput = screen.getByLabelText("Full Name");
    const emailInput = screen.getByLabelText("Work Email");
    const passwordInput = screen.getByLabelText("Password");
    const confirmInput = screen.getByLabelText("Confirm Password");
    const submitBtn = screen.getByRole("button", { name: "Create Account" });

    // Empty name error
    await user.click(submitBtn);
    expect(screen.getByRole("alert")).toHaveTextContent(/enter your full name/i);

    // Password mismatch
    await user.type(nameInput, "Test Patient");
    await user.type(emailInput, "test@clinic.org");
    await user.type(passwordInput, "StrongPass1");
    await user.type(confirmInput, "DifferentPass2");
    await user.click(submitBtn);
    expect(screen.getByRole("alert")).toHaveTextContent(/do not match/i);

    // Visibility toggles
    await user.click(screen.getByRole("button", { name: "Show password" }));
    expect(passwordInput).toHaveAttribute("type", "text");
    await user.click(screen.getByRole("button", { name: "Show confirm password" }));
    expect(confirmInput).toHaveAttribute("type", "text");

    // Matching password -> submits to POST /api/v1/auth/register without any privileged role
    await user.clear(confirmInput);
    await user.type(confirmInput, "StrongPass1");
    await user.click(submitBtn);

    await waitFor(() => expect(mockPush).toHaveBeenCalledWith("/dashboard"));
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://localhost:8000/api/v1/auth/register");
    expect(init.credentials).toBe("include");
    const sent = JSON.parse(String(init.body));
    expect(sent).toEqual({
      full_name: "Test Patient",
      email: "test@clinic.org",
      password: "StrongPass1",
      password_confirmation: "StrongPass1",
    });
    expect(sent).not.toHaveProperty("system_role");
    expect(sent).not.toHaveProperty("role");

    await assertNoAxeViolations(container);
  });

  it("displays backend duplicate email error without redirecting", async () => {
    const user = userEvent.setup();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            detail: {
              code: "email_already_registered",
              message: "An account with this email address already exists.",
            },
          }),
          { status: 409, headers: { "Content-Type": "application/json" } }
        )
      )
    );

    render(<RegisterPage />);
    await user.type(screen.getByLabelText("Full Name"), "Existing User");
    await user.type(screen.getByLabelText("Work Email"), "existing@clinic.org");
    await user.type(screen.getByLabelText("Password"), "StrongPass1");
    await user.type(screen.getByLabelText("Confirm Password"), "StrongPass1");
    await user.click(screen.getByRole("button", { name: "Create Account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /already exists/i
    );
    expect(mockPush).not.toHaveBeenCalled();
  });
});
