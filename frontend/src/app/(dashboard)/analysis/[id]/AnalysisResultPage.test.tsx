import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import AnalysisResultPage from "@/app/(dashboard)/analysis/[id]/page";
import type { UnifiedAnalysisResponse } from "@/lib/api/types";
import {
  clearRealAnalysesForTests,
  saveRealAnalysis,
} from "@/lib/real-analysis-store";

const { mockRouteParams } = vi.hoisted(() => ({
  mockRouteParams: { id: "ANL-2041" },
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    prefetch: vi.fn(),
    back: vi.fn(),
  }),
  usePathname: () => `/analysis/${mockRouteParams.id}`,
  useParams: () => ({ id: mockRouteParams.id }),
}));

// Has its own test; it would otherwise consume this file's single-use fetch mock.
vi.mock("@/components/analysis/CarotidMarkerCard", () => ({
  CarotidMarkerCard: () => null,
}));

function buildResponse(
  overrides: Partial<UnifiedAnalysisResponse> = {}
): UnifiedAnalysisResponse {
  return {
    request_id: "req-res-901",
    status: "completed",
    validation: {
      is_valid: true,
      category: "valid",
      reason: "Quality checks passed.",
      passed_checks: ["grayscale_std", "foreground_ratio"],
      failed_checks: [],
      metrics: {},
      thresholds: {},
    },
    image_dimensions: { width: 1024, height: 682 },
    analysis: {
      prediction: {
        status: "completed",
        analysis_id: "anl-901",
        predicted_grade: 4,
        predicted_label: "Proliferative DR",
        confidence: 0.91,
        confidence_percentage: 91.0,
        probabilities: [
          { grade: 0, label: "No DR", probability: 0.01, percentage: 1.0 },
          { grade: 1, label: "Mild NPDR", probability: 0.01, percentage: 1.0 },
          {
            grade: 2,
            label: "Moderate NPDR",
            probability: 0.03,
            percentage: 3.0,
          },
          { grade: 3, label: "Severe NPDR", probability: 0.04, percentage: 4.0 },
          {
            grade: 4,
            label: "Proliferative DR",
            probability: 0.91,
            percentage: 91.0,
          },
        ],
        model: {
          variant: "efficientnet_b0",
          architecture: "HybridDRPredictor",
          device: "cpu",
          use_ben_graham: true,
        },
        warnings: [],
        duration_ms: 48.0,
      },
      explainability: {
        status: "completed",
        reason: null,
        error: null,
        gradcam: {
          target_class: 4,
          target_class_label: "Proliferative DR",
          target_layer: "backbone.blocks.6",
          activation_shape: [1, 1280, 7, 7],
          heatmap_dimensions: { width: 1024, height: 682 },
          overlay_opacity: 0.45,
          heatmap_data_url: "data:image/png;base64,HEATMAPDATA",
          overlay_data_url: "data:image/png;base64,OVERLAYDATA",
        },
        duration_ms: 29.5,
      },
      visual_retrieval: {
        status: "completed",
        reason: null,
        error: null,
        query_id: "vq-901",
        query_embedding_model: "HybridDRPredictor",
        query_embedding_version: "1.0",
        embedding_dimension: 1280,
        model_fingerprint: "fp-901",
        distance_metric: "cosine",
        index_version: "idrid-v1",
        total_reference_cases_searched: 408,
        requested_top_k: 5,
        returned_count: 1,
        no_relevant_match: false,
        similar_cases: [
          {
            retrieval_rank: 1,
            case_id: "idrid_train_0012",
            dataset_name: "IDRiD",
            similarity_score: 0.934,
            distance: 0.066,
            icdr_grade: 4,
            icdr_label: "Proliferative DR",
            image_reference: null,
            metadata: {},
          },
        ],
        warnings: [],
        clinical_restrictions: [
          "Visually similar reference cases are not confirmed diagnoses.",
        ],
        duration_ms: 17.4,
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
      validation_duration_ms: 10.5,
      shared_preprocessing_reused: true,
      model_variant_requested: "efficientnet_b0",
      use_ben_graham: true,
      top_k_requested: 5,
      icdr_grade_filter: null,
    },
    limitations: ["AI-generated predictions require qualified clinical review."],
    clinical_disclaimer: "Decision support only.",
    processing_duration_ms: 105.4,
    ...overrides,
  };
}

describe("AnalysisResultPage real backend & partial-state rendering", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000");
    clearRealAnalysesForTests();
    mockRouteParams.id = "ANL-2041";
  });

  afterEach(() => {
    clearRealAnalysesForTests();
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("renders real ICDR prediction, Grad-CAM data URLs, Visual RAG matches, and Clinical RAG follow-up citations", async () => {
    const user = userEvent.setup();
    mockRouteParams.id = "req-res-901";

    saveRealAnalysis(buildResponse(), {
      fileName: "idrid_test_0000.jpg",
      eyeSide: "Right Eye (OD)",
      imagePreviewUrl: "data:image/png;base64,ORIGINALSCAN",
      patientId: "CASE-901",
    });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            query_id: "cq-901",
            question: "What defines PDR urgent referral?",
            answer:
              "Neovascularization on the disc or elsewhere indicates urgent vitreoretinal referral.",
            answer_status: "grounded",
            evidence_sufficient: true,
            abstention_reason: null,
            retrieved_chunks: [],
            citations: [
              {
                citation_id: "cit-1",
                chunk_id: "ICO-PDR-04",
                document_id: "doc-ico",
                document_title: "ICO Guidelines for Diabetic Eye Care",
                organization: "International Council of Ophthalmology",
                publication_year: 2017,
                page_number: 8,
                section: "Proliferative DR Referral",
                source_url: "https://example.org/ico",
                supporting_excerpt:
                  "Patients with neovascularization require prompt ophthalmologist evaluation.",
              },
            ],
            retrieval_metadata: {
              embedding_model: "BAAI/bge-base-en-v1.5",
              vector_backend: "FAISS",
              generation_mode: "extractive",
              total_indexed_chunks: 120,
              total_indexed_documents: 6,
              conflict_detected: false,
            },
            limitations: [],
            processing_duration_ms: 21.0,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      )
    );

    render(<AnalysisResultPage />);

    expect(screen.getByText("Real FastAPI Analysis")).toBeInTheDocument();
    expect(screen.getByText("91.0%")).toBeInTheDocument();
    expect(screen.getByText(/Backend Grad-CAM Overlay/i)).toBeInTheDocument();

    const overlayImg = screen.getByAltText("Model-generated Grad-CAM overlay");
    expect(overlayImg).toHaveAttribute(
      "src",
      "data:image/png;base64,OVERLAYDATA"
    );

    expect(screen.getByText(/idrid_train_0012/)).toBeInTheDocument();
    expect(screen.getByText(/No clinical question supplied/i)).toBeInTheDocument();

    const ragInput = screen.getByLabelText("Ask a Clinical Guideline Question");
    await user.type(ragInput, "What defines PDR urgent referral?");
    await user.click(screen.getByRole("button", { name: "Ask" }));

    await waitFor(() => {
      expect(
        screen.getByText(/Verified Guideline Citations \(1\)/i)
      ).toBeInTheDocument();
    });
    expect(
      screen.getByText("ICO Guidelines for Diabetic Eye Care")
    ).toBeInTheDocument();
    expect(screen.getByText("Page 8")).toBeInTheDocument();
  });

  it("renders partial results honestly when Grad-CAM and Visual RAG fail while preserving valid prediction", () => {
    mockRouteParams.id = "req-partial-902";
    const base = buildResponse();

    saveRealAnalysis(
      buildResponse({
        request_id: "req-partial-902",
        status: "partial",
        analysis: {
          ...base.analysis,
          explainability: {
            status: "failed",
            reason: "Grad-CAM failed",
            error: "Target convolution layer unavailable.",
            gradcam: null,
            duration_ms: 5.0,
          },
          visual_retrieval: {
            ...base.analysis.visual_retrieval,
            status: "failed",
            reason: "FAISS index missing",
            error: "Visual reference index not loaded.",
            similar_cases: [],
            returned_count: 0,
          },
          clinical_evidence: {
            ...base.analysis.clinical_evidence,
            status: "completed",
            question: "Out of scope question",
            answer_status: "insufficient_evidence",
            evidence_sufficient: false,
            abstention_reason:
              "Insufficient peer-reviewed guideline evidence in the indexed corpus.",
            answer: "Unable to answer from verified guidelines.",
          },
        },
      }),
      {
        fileName: "partial_scan.png",
        eyeSide: "Left Eye (OS)",
        imagePreviewUrl: null,
      }
    );

    render(<AnalysisResultPage />);

    expect(screen.getByText("Partial Analysis Completed")).toBeInTheDocument();
    expect(screen.getByText("Grad-CAM Unavailable")).toBeInTheDocument();
    expect(
      screen.getByText(/Target convolution layer unavailable\./i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Visual reference index not loaded\./i)
    ).toBeInTheDocument();
    expect(
      screen.getByText("Abstained (Insufficient Evidence)")
    ).toBeInTheDocument();
    // Valid ICDR prediction remains visible
    expect(screen.getByText("91.0%")).toBeInTheDocument();
  });

  it("keeps demonstration labeling explicit for seeded ANL-2041 sample records", () => {
    mockRouteParams.id = "ANL-2041";
    render(<AnalysisResultPage />);

    expect(
      screen.getByText(/Demonstration Data — Not an Actual AI Prediction/i)
    ).toBeInTheDocument();
  });
});
