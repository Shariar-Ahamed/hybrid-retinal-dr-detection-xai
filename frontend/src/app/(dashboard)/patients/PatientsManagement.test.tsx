import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/components/auth/AuthProvider";
import PatientsPage from "@/app/(dashboard)/patients/page";
import MyPatientProfilePage from "@/app/(dashboard)/patients/me/page";
import MyMedicalHistoryPage from "@/app/(dashboard)/patients/me/medical-history/page";
import MyConsentsPage from "@/app/(dashboard)/patients/me/consents/page";
import ClinicPatientDetailPage from "@/app/(dashboard)/patients/clinic/[clinicId]/[patientId]/page";
import { assertNoAxeViolations } from "@/test/test-utils";

const { mockRouteParams } = vi.hoisted(() => ({
  mockRouteParams: { clinicId: "clinic-1", patientId: "patient-1" },
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    prefetch: vi.fn(),
    back: vi.fn(),
  }),
  usePathname: () => "/patients",
  useParams: () => mockRouteParams,
}));

function makeUser(overrides: Record<string, unknown> = {}) {
  return {
    id: "user-1",
    full_name: "Test User",
    email: "test@example.org",
    phone: null,
    is_active: true,
    is_verified: true,
    system_role: "patient",
    roles: ["patient"],
    clinic_memberships: [],
    created_at: "2026-12-13T00:00:00Z",
    last_login_at: "2026-12-13T00:00:00Z",
    ...overrides,
  };
}

describe("Patient Management Frontend Pages", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000");
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("shows clinic directory for authorized technician with privacy scope notice and passes axe", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: RequestInfo | URL) => {
        const target = String(url);
        if (target.endsWith("/api/v1/auth/me")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                authenticated: true,
                csrf_token: "csrf-tech",
                user: makeUser({
                  full_name: "Tech Operator",
                  system_role: null,
                  roles: ["technician"],
                  clinic_memberships: [
                    {
                      membership_id: "m-1",
                      clinic_id: "clinic-1",
                      clinic_name: "Dhaka Eye Unit",
                      clinic_slug: "dhaka-eye",
                      role: "technician",
                      membership_status: "active",
                    },
                  ],
                }),
              }),
              { status: 200, headers: { "Content-Type": "application/json" } }
            )
          );
        }
        if (target.endsWith("/api/v1/patients/clinic/clinic-1")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                clinic_id: "clinic-1",
                clinic_name: "Dhaka Eye Unit",
                caller_role: "technician",
                patients: [
                  {
                    patient_id: "patient-1",
                    patient_ref: "PT-ABCD1234",
                    display_name: "Enrolled Patient One",
                    association_status: "active",
                    enrolled_at: "2026-12-13T00:00:00Z",
                    date_of_birth: null,
                    sex: null,
                    ai_screening_consent_granted: true,
                    clinical_data_storage_consent_granted: false,
                  },
                ],
              }),
              { status: 200, headers: { "Content-Type": "application/json" } }
            )
          );
        }
        return Promise.resolve(new Response("{}", { status: 404 }));
      })
    );

    const { container } = render(
      <AuthProvider>
        <PatientsPage />
      </AuthProvider>
    );

    expect(await screen.findByText("PT-ABCD1234")).toBeInTheDocument();
    expect(screen.getByText(/Technician Privacy Scope/i)).toBeInTheDocument();
    expect(screen.getByText("Intake Lookup Only")).toBeInTheDocument();
    await assertNoAxeViolations(container);
  });

  it("shows explicit access denied state for Researcher users on /patients", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            authenticated: true,
            csrf_token: "csrf-res",
            user: makeUser({
              full_name: "Researcher User",
              system_role: "researcher",
              roles: ["researcher"],
            }),
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      )
    );

    render(
      <AuthProvider>
        <PatientsPage />
      </AuthProvider>
    );

    expect(
      await screen.findByText("Identifiable Patient Access Restricted")
    ).toBeInTheDocument();
  });

  it("creates and saves patient profile on /patients/me", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(
      (url: RequestInfo | URL, init?: RequestInit) => {
        const target = String(url);
        if (target.endsWith("/api/v1/auth/me")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                authenticated: true,
                csrf_token: "csrf-pat",
                user: makeUser({ full_name: "Fatima Begum" }),
              }),
              { status: 200, headers: { "Content-Type": "application/json" } }
            )
          );
        }
        if (
          target.endsWith("/api/v1/patients/me/profile") &&
          (!init?.method || init.method === "GET")
        ) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                detail: {
                  code: "patient_profile_not_found",
                  message: "Patient profile has not been completed yet.",
                },
              }),
              { status: 404, headers: { "Content-Type": "application/json" } }
            )
          );
        }
        if (
          target.endsWith("/api/v1/patients/me/profile") &&
          init?.method === "POST"
        ) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                id: "pt-new",
                user_id: "user-1",
                patient_ref: "PT-99887766",
                display_name: "Fatima Begum",
                date_of_birth: null,
                sex: "female",
                contact_phone: "+8801700",
                emergency_contact_name: null,
                emergency_contact_phone: null,
                is_active: true,
                created_at: "2026-12-13T00:00:00Z",
                updated_at: "2026-12-13T00:00:00Z",
                clinic_associations: [],
              }),
              { status: 201, headers: { "Content-Type": "application/json" } }
            )
          );
        }
        return Promise.resolve(new Response("{}", { status: 404 }));
      }
    );
    vi.stubGlobal("fetch", fetchMock);

    render(
      <AuthProvider>
        <MyPatientProfilePage />
      </AuthProvider>
    );

    const createBtn = await screen.findByRole("button", {
      name: "Create Profile",
    });
    await user.type(screen.getByLabelText("Contact Phone (Optional)"), "+8801700");
    await user.click(createBtn);

    expect(
      await screen.findByText(/Patient profile created \(PT-99887766\)/i)
    ).toBeInTheDocument();
  });

  it("separates clinician-verified vs patient-reported history and submits self-reported entry", async () => {
    const user = userEvent.setup();
    let historyItems: Array<Record<string, unknown>> = [
      {
        id: "hist-clin-1",
        patient_id: "pt-1",
        clinic_id: "clinic-1",
        entry_source: "clinician_verified",
        diabetes_type: "type_2",
        diabetes_duration_years: 11,
        existing_diagnoses: ["Confirmed T2DM"],
        medical_conditions: [],
        family_history: [],
        current_medications: ["Metformin"],
        allergies: [],
        clinical_notes: "Ophthalmologist confirmed chart",
        recorded_by_user_id: "doc-1",
        verified_by_user_id: "doc-1",
        verified_at: "2026-12-12T00:00:00Z",
        created_at: "2026-12-12T00:00:00Z",
        updated_at: "2026-12-12T00:00:00Z",
      },
    ];

    vi.stubGlobal(
      "fetch",
      vi.fn((url: RequestInfo | URL, init?: RequestInit) => {
        const target = String(url);
        if (target.endsWith("/api/v1/auth/me")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                authenticated: true,
                csrf_token: "csrf-hist",
                user: makeUser(),
              }),
              { status: 200, headers: { "Content-Type": "application/json" } }
            )
          );
        }
        if (
          target.endsWith("/api/v1/patients/me/medical-history") &&
          init?.method === "POST"
        ) {
          const added = {
            ...historyItems[0],
            id: "hist-pat-2",
            clinic_id: null,
            entry_source: "patient_reported",
            verified_by_user_id: null,
            verified_at: null,
            clinical_notes: "Self-reported note",
          };
          historyItems = [added, ...historyItems];
          return Promise.resolve(
            new Response(JSON.stringify(added), {
              status: 201,
              headers: { "Content-Type": "application/json" },
            })
          );
        }
        if (target.endsWith("/api/v1/patients/me/medical-history")) {
          return Promise.resolve(
            new Response(JSON.stringify(historyItems), {
              status: 200,
              headers: { "Content-Type": "application/json" },
            })
          );
        }
        return Promise.resolve(new Response("{}", { status: 404 }));
      })
    );

    render(
      <AuthProvider>
        <MyMedicalHistoryPage />
      </AuthProvider>
    );

    expect(
      await screen.findByText("Ophthalmologist confirmed chart")
    ).toBeInTheDocument();
    expect(screen.getByText("Clinician Verified")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Additional Notes"), "Self-reported note");
    await user.click(
      screen.getByRole("button", { name: "Submit Reported History" })
    );

    expect(await screen.findByText("Self-reported note")).toBeInTheDocument();
    expect(screen.getByText("Patient Reported")).toBeInTheDocument();
  });

  it("supports independent consent granting and withdrawal on /patients/me/consents", async () => {
    const user = userEvent.setup();
    let consentsState: {
      patient_id: string;
      effective_statuses: Array<Record<string, unknown>>;
      history: Array<Record<string, unknown>>;
    } = {
      patient_id: "pt-1",
      effective_statuses: [
        {
          consent_type: "ai_screening",
          is_granted_active: true,
          latest_status: "granted",
          latest_document_version: "v1.0",
          latest_consent_id: "con-1",
          updated_at: "2026-12-13T00:00:00Z",
        },
        {
          consent_type: "clinical_data_storage",
          is_granted_active: false,
          latest_status: null,
          latest_document_version: null,
          latest_consent_id: null,
          updated_at: null,
        },
        {
          consent_type: "clinic_sharing",
          is_granted_active: false,
          latest_status: null,
          latest_document_version: null,
          latest_consent_id: null,
          updated_at: null,
        },
        {
          consent_type: "research_deidentified",
          is_granted_active: false,
          latest_status: null,
          latest_document_version: null,
          latest_consent_id: null,
          updated_at: null,
        },
      ],
      history: [
        {
          id: "con-1",
          patient_id: "pt-1",
          clinic_id: null,
          consent_type: "ai_screening",
          purpose: "AI screening consent",
          document_version: "v1.0",
          status: "granted",
          granted_at: "2026-12-13T00:00:00Z",
          withdrawn_at: null,
          withdrawal_reason: null,
          recorded_by_user_id: "user-1",
          withdrawn_by_user_id: null,
          created_at: "2026-12-13T00:00:00Z",
        },
      ],
    };

    vi.stubGlobal(
      "fetch",
      vi.fn((url: RequestInfo | URL, init?: RequestInit) => {
        const target = String(url);
        if (target.endsWith("/api/v1/auth/me")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                authenticated: true,
                csrf_token: "csrf-con",
                user: makeUser(),
              }),
              { status: 200, headers: { "Content-Type": "application/json" } }
            )
          );
        }
        if (
          target.endsWith("/api/v1/patients/me/consents/con-1/withdraw") &&
          init?.method === "POST"
        ) {
          consentsState = {
            ...consentsState,
            effective_statuses: consentsState.effective_statuses.map((s) =>
              s.consent_type === "ai_screening"
                ? { ...s, is_granted_active: false, latest_status: "withdrawn" }
                : s
            ),
            history: [
              {
                ...consentsState.history[0],
                status: "withdrawn",
                withdrawn_at: "2026-12-13T01:00:00Z",
              },
            ],
          };
          return Promise.resolve(
            new Response(JSON.stringify(consentsState.history[0]), {
              status: 200,
              headers: { "Content-Type": "application/json" },
            })
          );
        }
        if (target.endsWith("/api/v1/patients/me/consents")) {
          return Promise.resolve(
            new Response(JSON.stringify(consentsState), {
              status: 200,
              headers: { "Content-Type": "application/json" },
            })
          );
        }
        return Promise.resolve(new Response("{}", { status: 404 }));
      })
    );

    render(
      <AuthProvider>
        <MyConsentsPage />
      </AuthProvider>
    );

    const withdrawBtn = await screen.findByRole("button", {
      name: "Withdraw",
    });
    await user.click(withdrawBtn);
    await user.click(
      await screen.findByRole("button", { name: "Confirm Withdrawal" })
    );

    await waitFor(() =>
      expect(
        screen.getByText("Consent withdrawn cleanly and logged.")
      ).toBeInTheDocument()
    );
  });

  it("renders unauthorized clinic error honestly on ClinicPatientDetailPage", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: RequestInfo | URL) => {
        const target = String(url);
        if (target.endsWith("/api/v1/auth/me")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                authenticated: true,
                csrf_token: "csrf-doc",
                user: makeUser({
                  system_role: null,
                  roles: ["ophthalmologist"],
                }),
              }),
              { status: 200, headers: { "Content-Type": "application/json" } }
            )
          );
        }
        return Promise.resolve(
          new Response(
            JSON.stringify({
              detail: {
                code: "clinic_access_denied",
                message:
                  "Active membership in the requested clinic is required.",
              },
            }),
            { status: 403, headers: { "Content-Type": "application/json" } }
          )
        );
      })
    );

    render(
      <AuthProvider>
        <ClinicPatientDetailPage />
      </AuthProvider>
    );

    expect(
      await screen.findByText(
        "Active membership in the requested clinic is required."
      )
    ).toBeInTheDocument();
  });
});
