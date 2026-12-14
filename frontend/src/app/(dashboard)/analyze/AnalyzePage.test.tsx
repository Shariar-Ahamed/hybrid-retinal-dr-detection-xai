import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AnalyzePage from "@/app/(dashboard)/analyze/page";
import { clearRealAnalysesForTests, getRealAnalysisById } from "@/lib/real-analysis-store";

const { mockPush } = vi.hoisted(() => ({
  mockPush: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: mockPush,
    replace: vi.fn(),
    prefetch: vi.fn(),
    back: vi.fn(),
  }),
  usePathname: () => "/analyze",
  useParams: () => ({}),
}));

const HEALTH_READY = {
  status: "ok",
  app_name: "PredictRX Retina API",
  version: "0.1.0",
  environment: "development",
  timestamp: "2026-12-13T12:00:00Z",
  model: {
    ready: true,
    status: "ready",
    active_variant: "efficientnet_b0",
    available_variants: {
      efficientnet_b0: true,
      densenet121: false,
      resnet50: false,
    },
    checkpoint_path: "models/eff.pth",
    checkpoint_exists: true,
    error: null,
  },
  device: {
    configured: "auto",
    resolved: "cpu",
    cuda_available: false,
    device_name: "CPU",
  },
};

const VALID_ANALYSIS_RESPONSE = {
  request_id: "req-live-202",
  status: "completed",
  validation: {
    is_valid: true,
    category: "valid",
    reason: "Image quality checks passed.",
    passed_checks: ["grayscale_std", "foreground_ratio"],
    failed_checks: [],
    metrics: {},
    thresholds: {},
  },
  image_dimensions: { width: 640, height: 480 },
  analysis: {
    prediction: {
      status: "completed",
      analysis_id: "anl-live-202",
      predicted_grade: 3,
      predicted_label: "Severe NPDR",
      confidence: 0.78,
      confidence_percentage: 78.0,
      probabilities: [
        { grade: 0, label: "No DR", probability: 0.02, percentage: 2.0 },
        { grade: 1, label: "Mild NPDR", probability: 0.05, percentage: 5.0 },
        { grade: 2, label: "Moderate NPDR", probability: 0.1, percentage: 10.0 },
        { grade: 3, label: "Severe NPDR", probability: 0.78, percentage: 78.0 },
        { grade: 4, label: "Proliferative DR", probability: 0.05, percentage: 5.0 },
      ],
      model: {
        variant: "efficientnet_b0",
        architecture: "HybridDRPredictor",
        device: "cpu",
        use_ben_graham: true,
      },
      warnings: [],
      duration_ms: 52.3,
    },
    explainability: {
      status: "completed",
      reason: null,
      error: null,
      gradcam: {
        target_class: 3,
        target_class_label: "Severe NPDR",
        target_layer: "backbone.blocks.6",
        activation_shape: [1, 1280, 7, 7],
        heatmap_dimensions: { width: 640, height: 480 },
        overlay_opacity: 0.45,
        heatmap_data_url: "data:image/png;base64,AAA",
        overlay_data_url: "data:image/png;base64,BBB",
      },
      duration_ms: 33.1,
    },
    visual_retrieval: {
      status: "completed",
      reason: null,
      error: null,
      query_id: "vq-202",
      query_embedding_model: "HybridDRPredictor",
      query_embedding_version: "1.0",
      embedding_dimension: 1280,
      model_fingerprint: "fp-202",
      distance_metric: "cosine",
      index_version: "idrid-v1",
      total_reference_cases_searched: 408,
      requested_top_k: 5,
      returned_count: 1,
      no_relevant_match: false,
      similar_cases: [
        {
          retrieval_rank: 1,
          case_id: "idrid_train_0042",
          dataset_name: "IDRiD",
          similarity_score: 0.89,
          distance: 0.11,
          icdr_grade: 3,
          icdr_label: "Severe NPDR",
          image_reference: null,
          metadata: {},
        },
      ],
      warnings: [],
      clinical_restrictions: ["Reference only."],
      duration_ms: 15.0,
    },
    clinical_evidence: {
      status: "skipped",
      reason: "No clinical question supplied.",
      error: null,
      query_id: null,
      question: null,
      answer_status: null,
      evidence_sufficient: null,
      abstention_reason: null,
      answer: null,
      citations: [],
      retrieved_chunks: [],
      retrieval_metadata: null,
      limitations: [],
      duration_ms: 0,
    },
  },
  metadata: {
    validation_duration_ms: 11.2,
    shared_preprocessing_reused: true,
    model_variant_requested: "efficientnet_b0",
    use_ben_graham: true,
    top_k_requested: 5,
    icdr_grade_filter: null,
  },
  limitations: ["Requires clinical review."],
  clinical_disclaimer: "Decision support only.",
  processing_duration_ms: 111.6,
};

describe("AnalyzePage real FastAPI integration", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000");
    clearRealAnalysesForTests();
    mockPush.mockReset();
  });

  afterEach(() => {
    clearRealAnalysesForTests();
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("uploads a retinal scan, prevents duplicate submission, saves real result, and navigates", async () => {
    const user = userEvent.setup();
    let resolveAnalysis!: (res: Response) => void;
    const analysisPromise = new Promise<Response>((resolve) => {
      resolveAnalysis = resolve;
    });

    const fetchMock = vi.fn((url: RequestInfo | URL) => {
      if (String(url).endsWith("/api/v1/health")) {
        return Promise.resolve(
          new Response(JSON.stringify(HEALTH_READY), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          })
        );
      }
      return analysisPromise;
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<AnalyzePage />);

    await waitFor(() => {
      expect(screen.getByText("Model Ready")).toBeInTheDocument();
    });

    const fileInput = screen.getByLabelText("Upload retinal fundus image");
    const validPng = new File(["binarypng"], "patient_od.png", {
      type: "image/png",
    });
    fireEvent.change(fileInput, { target: { files: [validPng] } });

    const analyzeBtn = screen.getByRole("button", {
      name: /Analyze Retinal Image/i,
    });
    expect(analyzeBtn).toBeEnabled();

    await user.click(analyzeBtn);
    await user.click(analyzeBtn);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Cancel" })).toBeInTheDocument();
    });

    // Only one POST /api/v1/analysis call despite double-click
    const postCalls = fetchMock.mock.calls.filter(([u]) =>
      String(u).endsWith("/api/v1/analysis")
    );
    expect(postCalls).toHaveLength(1);

    resolveAnalysis(
      new Response(JSON.stringify(VALID_ANALYSIS_RESPONSE), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );

    await waitFor(() => {
      expect(
        screen.getByText(/Backend Analysis Completed/i)
      ).toBeInTheDocument();
    });
    expect(screen.getByText(/78\.0% confidence/i)).toBeInTheDocument();
    expect(getRealAnalysisById("req-live-202")).toBeDefined();

    await user.click(
      screen.getByRole("button", { name: /Open Full Result Page/i })
    );
    expect(mockPush).toHaveBeenCalledWith("/analysis/req-live-202");
  });

  it("displays structured OOD validation errors cleanly without storing fake predictions", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn((url: RequestInfo | URL) => {
      if (String(url).endsWith("/api/v1/health")) {
        return Promise.resolve(
          new Response(JSON.stringify(HEALTH_READY), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          })
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            detail: {
              code: "validation_ood",
              message: "Out-of-distribution image rejected by quality gate.",
              validation: {
                is_valid: false,
                category: "ood",
                reason: "Red/blue channel ratio failed.",
                passed_checks: [],
                failed_checks: ["red_blue_ratio"],
                metrics: {},
                thresholds: {},
              },
            },
          }),
          { status: 422, headers: { "Content-Type": "application/json" } }
        )
      );
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<AnalyzePage />);

    const fileInput = screen.getByLabelText("Upload retinal fundus image");
    fireEvent.change(fileInput, {
      target: {
        files: [new File(["ood"], "non_fundus.png", { type: "image/png" })],
      },
    });

    await user.click(
      screen.getByRole("button", { name: /Analyze Retinal Image/i })
    );

    await waitFor(() => {
      expect(screen.getByText("Analysis Request Failed")).toBeInTheDocument();
    });
    expect(
      screen.getByText("Out-of-distribution image rejected by quality gate.")
    ).toBeInTheDocument();
    expect(screen.getByText("Red/blue channel ratio failed.")).toBeInTheDocument();
  });

  it("supports cancelling an active request cleanly", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn((url: RequestInfo | URL) => {
      if (String(url).endsWith("/api/v1/health")) {
        return Promise.resolve(
          new Response(JSON.stringify(HEALTH_READY), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          })
        );
      }
      return new Promise<Response>(() => {});
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<AnalyzePage />);
    const fileInput = screen.getByLabelText("Upload retinal fundus image");
    fireEvent.change(fileInput, {
      target: {
        files: [new File(["png"], "slow.png", { type: "image/png" })],
      },
    });

    await user.click(
      screen.getByRole("button", { name: /Analyze Retinal Image/i })
    );
    const cancelBtn = await screen.findByRole("button", { name: "Cancel" });
    await user.click(cancelBtn);

    expect(screen.getByText("Analysis Cancelled")).toBeInTheDocument();
  });
});
