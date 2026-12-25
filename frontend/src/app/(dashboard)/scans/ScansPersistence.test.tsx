import React from "react";
import { beforeEach, afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AnalyzePage from "@/app/(dashboard)/analyze/page";
import HistoryPage from "@/app/(dashboard)/history/page";
import { PersistedAnalysisView } from "@/components/analysis/PersistedAnalysisView";
import type {
  AuthenticatedUser,
  PersistedAnalysisDetailResponse,
  ScanHistoryResponse,
} from "@/lib/api/types";

const { mockPush, mockAuthState } = vi.hoisted(() => ({
  mockPush: vi.fn(),
  mockAuthState: {
    user: null as AuthenticatedUser | null,
    csrfToken: "csrf-test-token",
    status: "authenticated" as const,
  },
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: mockPush,
    replace: vi.fn(),
    prefetch: vi.fn(),
    back: vi.fn(),
  }),
  usePathname: () => "/history",
  useParams: () => ({}),
}));

vi.mock("@/components/auth/AuthProvider", () => ({
  useOptionalAuth: () => ({
    user: mockAuthState.user,
    csrfToken: mockAuthState.csrfToken,
    status: mockAuthState.status,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
  }),
  formatRoleLabel: (role?: string | null) =>
    role ? role.replace(/_/g, " ") : "Unassigned",
}));

const PATIENT_USER: AuthenticatedUser = {
  id: "user-pat-1",
  full_name: "Patient One",
  email: "pat1@example.org",
  phone: null,
  system_role: "patient",
  roles: ["patient"],
  clinic_memberships: [],
  is_active: true,
  is_verified: true,
  created_at: "2026-12-10T00:00:00Z",
  last_login_at: "2026-12-13T00:00:00Z",
};

const RESEARCHER_USER: AuthenticatedUser = {
  ...PATIENT_USER,
  id: "user-res-1",
  full_name: "Dr. Researcher",
  email: "res@research.org",
  system_role: "researcher",
  roles: ["researcher"],
};

const PERSISTED_DETAIL: PersistedAnalysisDetailResponse = {
  analysis_id: "55555555-5555-5555-5555-555555555555",
  analysis_ref: "ANL-TEST01",
  request_id: "req-test-1",
  scan: {
    scan_id: "44444444-4444-4444-4444-444444444444",
    scan_ref: "SCN-TEST01",
    patient_id: "33333333-3333-3333-3333-333333333333",
    patient_ref: "PT-0001",
    patient_display_name: "Patient One",
    clinic_id: null,
    clinic_name: null,
    eye_side: "OS",
    original_filename: "fundus_os.png",
    mime_type: "image/png",
    file_size_bytes: 12000,
    image_width: 640,
    image_height: 480,
    processing_status: "completed",
    retention_status: "active",
    uploaded_at: "2026-12-13T10:00:00Z",
    ai_screening_consent_version: "v1.0",
    clinical_storage_consent_version: "v1.0",
    latest_analysis_id: "55555555-5555-5555-5555-555555555555",
    latest_analysis_ref: "ANL-TEST01",
    latest_analysis_status: "completed",
    predicted_grade: 2,
    predicted_label: "Moderate",
    confidence_percentage: 86.4,
    image_url: "/api/v1/scans/44444444-4444-4444-4444-444444444444/image",
  },
  model_variant: "efficientnet_b0",
  model_version: "1.0",
  predicted_grade: 2,
  predicted_label: "Moderate",
  confidence: 0.864,
  confidence_percentage: 86.4,
  probabilities: [
    { grade: 0, label: "No DR", probability: 0.04, percentage: 4.0 },
    { grade: 1, label: "Mild", probability: 0.06, percentage: 6.0 },
    { grade: 2, label: "Moderate", probability: 0.864, percentage: 86.4 },
    { grade: 3, label: "Severe", probability: 0.026, percentage: 2.6 },
    { grade: 4, label: "Proliferative DR", probability: 0.01, percentage: 1.0 },
  ],
  analysis_status: "completed",
  validation: {
    is_valid: true,
    category: "valid",
    reason: "Retinal quality gates passed.",
    passed_checks: ["grayscale_std", "foreground_ratio"],
    failed_checks: [],
    metrics: {},
    thresholds: {},
  },
  explainability_status: "completed",
  visual_rag_status: "completed",
  clinical_rag_status: "completed",
  warnings: [],
  limitations: [],
  clinical_disclaimer: "AI-assisted screening record requiring ophthalmologist review.",
  processing_duration_ms: 95.0,
  error_code: null,
  error_message: null,
  artifacts: [
    {
      artifact_id: "art-hm-1",
      artifact_type: "gradcam_heatmap",
      mime_type: "image/png",
      file_size_bytes: 512,
      checksum_sha256: "abc",
      content_url: "/api/v1/scans/44444444-4444-4444-4444-444444444444/artifacts/art-hm-1/content",
      metadata: { target_layer: "features.8.0" },
      created_at: "2026-12-13T10:00:01Z",
    },
    {
      artifact_id: "art-ov-1",
      artifact_type: "gradcam_overlay",
      mime_type: "image/png",
      file_size_bytes: 512,
      checksum_sha256: "def",
      content_url: "/api/v1/scans/44444444-4444-4444-4444-444444444444/artifacts/art-ov-1/content",
      metadata: { target_layer: "features.8.0" },
      created_at: "2026-12-13T10:00:01Z",
    },
    {
      artifact_id: "art-vr-1",
      artifact_type: "visual_rag_metadata",
      mime_type: "application/json",
      file_size_bytes: null,
      checksum_sha256: null,
      content_url: null,
      metadata: {
        total_reference_cases_searched: 408,
        similar_cases: [
          {
            retrieval_rank: 1,
            case_id: "IDRiD_042",
            dataset_name: "IDRiD",
            similarity_score: 0.91,
            distance: 0.09,
            icdr_grade: 2,
            icdr_label: "Moderate",
          },
        ],
      },
      created_at: "2026-12-13T10:00:01Z",
    },
    {
      artifact_id: "art-cr-1",
      artifact_type: "clinical_rag_metadata",
      mime_type: "application/json",
      file_size_bytes: null,
      checksum_sha256: null,
      content_url: null,
      metadata: {
        answer_status: "grounded",
        answer: "Moderate NPDR recommends 3 to 6 month dilated ophthalmology follow-up.",
        citations: [
          {
            citation_id: "CIT-1",
            document_title: "ICO Guidelines for Diabetic Eye Care",
            organization: "ICO",
            publication_year: 2018,
            page_number: 14,
            section: "Follow-up",
            supporting_excerpt: "Re-examine every 3 to 6 months.",
          },
        ],
      },
      created_at: "2026-12-13T10:00:01Z",
    },
  ],
  events: [
    {
      event_id: "ev-1",
      scan_id: "44444444-4444-4444-4444-444444444444",
      scan_ref: "SCN-TEST01",
      analysis_id: "55555555-5555-5555-5555-555555555555",
      event_type: "analysis_completed",
      status: "completed",
      detail: "ICDR Grade 2 (Moderate) completed.",
      occurred_at: "2026-12-13T10:00:01Z",
    },
  ],
  created_at: "2026-12-13T10:00:00Z",
  completed_at: "2026-12-13T10:00:01Z",
};

describe("Prompt 13: Persistent Screening, Analysis View, and Paginated History", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000");
    mockPush.mockReset();
    mockAuthState.user = PATIENT_USER;
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    mockAuthState.user = null;
  });

  it("alerts when active screening/storage consent is missing before persistent upload", async () => {
    const fetchMock = vi.fn((url: RequestInfo | URL) => {
      const target = String(url);
      if (target.endsWith("/api/v1/health")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: "ok",
              app_name: "PredictRX",
              version: "0.1.0",
              environment: "test",
              timestamp: "2026-12-13T00:00:00Z",
              model: { ready: true, status: "ready", active_variant: "efficientnet_b0", available_variants: {}, checkpoint_path: "m.pth", checkpoint_exists: true, error: null },
              device: { configured: "cpu", resolved: "cpu", cuda_available: false, device_name: "CPU" },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      if (target.endsWith("/api/v1/patients/me/profile")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              id: "33333333-3333-3333-3333-333333333333",
              user_id: "user-pat-1",
              patient_ref: "PT-0001",
              display_name: "Patient One",
              is_active: true,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      if (target.endsWith("/api/v1/patients/me/consents")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              patient_id: "33333333-3333-3333-3333-333333333333",
              effective_statuses: [
                { consent_type: "ai_screening", is_granted_active: false, latest_status: null, latest_document_version: null, latest_consent_id: null, updated_at: null },
                { consent_type: "clinical_data_storage", is_granted_active: false, latest_status: null, latest_document_version: null, latest_consent_id: null, updated_at: null },
              ],
              history: [],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          )
        );
      }
      return Promise.resolve(new Response("{}", { status: 404 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<AnalyzePage />);
    expect(
      await screen.findByText(
        /Active AI Screening and Clinical Storage consents are required/i
      )
    ).toBeInTheDocument();
    expect(screen.getByText(/AI Consent: Missing/i)).toBeInTheDocument();
  });

  it("renders PersistedAnalysisView with authorized image URLs, Grad-CAM toggles, Visual RAG, and Clinical RAG citations", async () => {
    const user = userEvent.setup();
    render(<PersistedAnalysisView detail={PERSISTED_DETAIL} />);

    expect(screen.getAllByText("SCN-TEST01").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("ANL-TEST01")).toBeInTheDocument();
    expect(screen.getAllByText("86.4%").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/IDRiD_042/i)).toBeInTheDocument();
    expect(screen.getByText(/ICO Guidelines for Diabetic Eye Care/i)).toBeInTheDocument();

    const imgs = screen.getAllByRole("img");
    expect(
      imgs.some((img) =>
        img.getAttribute("src")?.includes("/api/v1/scans/44444444-4444-4444-4444-444444444444/image")
      )
    ).toBe(true);
    expect(
      imgs.some((img) =>
        img.getAttribute("src")?.includes("/artifacts/art-ov-1/content")
      )
    ).toBe(true);

    await user.click(screen.getByRole("button", { name: "Heatmap" }));
    expect(
      screen
        .getAllByRole("img")
        .some((img) => img.getAttribute("src")?.includes("/artifacts/art-hm-1/content"))
    ).toBe(true);
  });

  it("loads paginated patient history and supports status filter + next page queries", async () => {
    const user = userEvent.setup();
    const page1: ScanHistoryResponse = {
      patient_id: "33333333-3333-3333-3333-333333333333",
      patient_ref: "PT-0001",
      patient_display_name: "Patient One",
      total: 12,
      limit: 10,
      offset: 0,
      items: [PERSISTED_DETAIL.scan],
      timeline: PERSISTED_DETAIL.events,
    };
    const fetchMock = vi.fn<
      (url: RequestInfo | URL, init?: RequestInit) => Promise<Response>
    >(() =>
      Promise.resolve(
        new Response(JSON.stringify(page1), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    render(<HistoryPage />);

    expect((await screen.findAllByText("SCN-TEST01")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Patient Scan Timeline")).toBeInTheDocument();
    expect(screen.getByText(/ICDR Grade 2 \(Moderate\) completed\./i)).toBeInTheDocument();

    const nextBtn = screen.getByRole("button", { name: "Next" });
    await user.click(nextBtn);

    await waitFor(() => {
      const calledUrls = fetchMock.mock.calls.map((c) => String(c[0]));
      expect(calledUrls.some((u) => u.includes("offset=10"))).toBe(true);
    });

    fireEvent.change(screen.getByLabelText("Processing Status"), {
      target: { value: "completed" },
    });

    await waitFor(() => {
      const calledUrls = fetchMock.mock.calls.map((c) => String(c[0]));
      expect(calledUrls.some((u) => u.includes("status=completed"))).toBe(true);
    });
  });

  it("shows access restriction message for Researcher on Patient Scan History", async () => {
    mockAuthState.user = RESEARCHER_USER;
    render(<HistoryPage />);
    expect(
      await screen.findByText(/Identifiable Scan History Restricted/i)
    ).toBeInTheDocument();
  });
});
