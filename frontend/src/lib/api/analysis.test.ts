import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiConfigurationError, buildApiUrl, getApiBaseUrl } from "@/lib/api/config";
import { apiRequestJson } from "@/lib/api/client";
import {
  buildUnifiedAnalysisFormData,
  fetchBackendHealth,
  queryClinicalRag,
  submitUnifiedAnalysis,
} from "@/lib/api/analysis";
import type { UnifiedAnalysisResponse } from "@/lib/api/types";

function makeValidUnifiedPayload(
  overrides: Partial<UnifiedAnalysisResponse> = {}
): UnifiedAnalysisResponse {
  return {
    request_id: "req-api-001",
    status: "completed",
    validation: {
      is_valid: true,
      category: "valid",
      reason: "Retinal fundus checks passed.",
      passed_checks: ["grayscale_std", "foreground_ratio"],
      failed_checks: [],
      metrics: { grayscale_std: 48.2 },
      thresholds: { min_grayscale_std: 12.0 },
    },
    image_dimensions: { width: 512, height: 512 },
    analysis: {
      prediction: {
        status: "completed",
        analysis_id: "anl-001",
        predicted_grade: 2,
        predicted_label: "Moderate NPDR",
        confidence: 0.84,
        confidence_percentage: 84.0,
        probabilities: [
          { grade: 0, label: "No DR", probability: 0.04, percentage: 4.0 },
          { grade: 1, label: "Mild NPDR", probability: 0.07, percentage: 7.0 },
          {
            grade: 2,
            label: "Moderate NPDR",
            probability: 0.84,
            percentage: 84.0,
          },
          {
            grade: 3,
            label: "Severe NPDR",
            probability: 0.04,
            percentage: 4.0,
          },
          {
            grade: 4,
            label: "Proliferative DR",
            probability: 0.01,
            percentage: 1.0,
          },
        ],
        model: {
          variant: "efficientnet_b0",
          architecture: "HybridDRPredictor",
          device: "cpu",
          use_ben_graham: true,
        },
        warnings: [],
        duration_ms: 41.5,
      },
      explainability: {
        status: "completed",
        reason: null,
        error: null,
        gradcam: {
          target_class: 2,
          target_class_label: "Moderate NPDR",
          target_layer: "backbone.blocks.6",
          activation_shape: [1, 1280, 7, 7],
          heatmap_dimensions: { width: 512, height: 512 },
          overlay_opacity: 0.45,
          heatmap_data_url: "data:image/png;base64,iVBORw0KGgo=",
          overlay_data_url: "data:image/png;base64,iVBORw0KGgo=",
        },
        duration_ms: 28.0,
      },
      visual_retrieval: {
        status: "completed",
        reason: null,
        error: null,
        query_id: "vq-001",
        query_embedding_model: "HybridDRPredictor",
        query_embedding_version: "1.0",
        embedding_dimension: 1280,
        model_fingerprint: "abc123",
        distance_metric: "cosine",
        index_version: "idrid-v1",
        total_reference_cases_searched: 408,
        requested_top_k: 5,
        returned_count: 1,
        no_relevant_match: false,
        similar_cases: [
          {
            retrieval_rank: 1,
            case_id: "idrid_train_0010",
            dataset_name: "IDRiD",
            similarity_score: 0.91,
            distance: 0.09,
            icdr_grade: 2,
            icdr_label: "Moderate NPDR",
            image_reference: null,
            metadata: {},
          },
        ],
        warnings: [],
        clinical_restrictions: [
          "Visually similar reference cases are not confirmed diagnoses.",
        ],
        duration_ms: 14.0,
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
      validation_duration_ms: 12.1,
      shared_preprocessing_reused: true,
      model_variant_requested: "efficientnet_b0",
      use_ben_graham: true,
      top_k_requested: 5,
      icdr_grade_filter: null,
    },
    limitations: ["AI-generated predictions require qualified clinical review."],
    clinical_disclaimer: "Decision support only.",
    processing_duration_ms: 95.6,
    ...overrides,
  };
}

describe("PredictRX API client & config", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000/");
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("validates NEXT_PUBLIC_API_BASE_URL configuration strictly", () => {
    expect(getApiBaseUrl()).toBe("http://localhost:8000");

    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "");
    expect(() => getApiBaseUrl()).toThrowError(ApiConfigurationError);

    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "not-a-url");
    expect(() => getApiBaseUrl()).toThrowError(ApiConfigurationError);

    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "ftp://localhost:8000");
    expect(() => getApiBaseUrl()).toThrowError(ApiConfigurationError);

    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://shariar-ahamed-retinarag-api.hf.space/");
    expect(buildApiUrl("/api/v1/auth/register")).toBe("/api/v1/auth/register");
  });

  it("builds FormData with exact backend field names and omits blank optional fields", () => {
    const file = new File(["img"], "scan.png", { type: "image/png" });
    const fd = buildUnifiedAnalysisFormData({
      file,
      modelVariant: "efficientnet_b0",
      clinicalQuestion: "   ",
      topK: 5,
      icdrGrade: null,
      useBenGraham: true,
      includeGradcam: true,
    });

    expect(fd.get("file")).toBeInstanceOf(File);
    expect(fd.has("clinical_question")).toBe(false);
    expect(fd.get("top_k")).toBe("5");
    expect(fd.has("icdr_grade")).toBe(false);
    expect(fd.get("model_variant")).toBe("efficientnet_b0");
    expect(fd.get("use_ben_graham")).toBe("true");
    expect(fd.get("include_gradcam")).toBe("true");

    const fdWithQuestion = buildUnifiedAnalysisFormData({
      file,
      clinicalQuestion: " What is severe NPDR? ",
      icdrGrade: 3,
    });
    expect(fdWithQuestion.get("clinical_question")).toBe("What is severe NPDR?");
    expect(fdWithQuestion.get("icdr_grade")).toBe("3");
  });

  it("submits multipart POST /api/v1/analysis without forcing Content-Type header", async () => {
    const payload = makeValidUnifiedPayload();
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(payload), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );
    vi.stubGlobal("fetch", fetchMock);

    const file = new File(["pngdata"], "retina.png", { type: "image/png" });
    const result = await submitUnifiedAnalysis({ file, topK: 5 });

    expect(result.request_id).toBe("req-api-001");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://localhost:8000/api/v1/analysis");
    expect(init.method).toBe("POST");
    expect(init.body).toBeInstanceOf(FormData);
    expect(init.headers).toBeUndefined();
  });

  it("maps structured backend validation and checkpoint errors into ApiClientError", async () => {
    const oodBody = {
      detail: {
        code: "validation_ood",
        message: "Rejected as out-of-distribution image.",
        validation: {
          is_valid: false,
          category: "ood",
          reason: "Red/blue channel ratio outside fundus range.",
          passed_checks: [],
          failed_checks: ["red_blue_ratio"],
          metrics: {},
          thresholds: {},
        },
      },
    };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify(oodBody), {
          status: 422,
          headers: { "Content-Type": "application/json" },
        })
      )
    );

    const file = new File(["bad"], "cat.png", { type: "image/png" });
    await expect(submitUnifiedAnalysis({ file })).rejects.toMatchObject({
      name: "ApiClientError",
      code: "validation_ood",
      status: 422,
      validation: expect.objectContaining({ category: "ood" }),
    });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch"))
    );
    await expect(fetchBackendHealth()).rejects.toMatchObject({
      name: "ApiClientError",
      code: "network_error",
      isNetworkError: true,
    });
  });

  it("rejects incomplete analysis JSON instead of fabricating missing predictions", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ request_id: "broken" }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      )
    );

    const file = new File(["png"], "scan.png", { type: "image/png" });
    await expect(submitUnifiedAnalysis({ file })).rejects.toMatchObject({
      name: "ApiClientError",
      code: "malformed_response",
    });
  });

  it("queries Clinical RAG JSON endpoint with explicit headers", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          query_id: "q-1",
          question: "When to refer PDR?",
          answer: "Urgent ophthalmologist referral.",
          answer_status: "grounded",
          evidence_sufficient: true,
          abstention_reason: null,
          retrieved_chunks: [],
          citations: [],
          retrieval_metadata: {
            embedding_model: "BAAI/bge-base-en-v1.5",
            vector_backend: "FAISS",
            generation_mode: "extractive",
            total_indexed_chunks: 120,
            total_indexed_documents: 6,
            conflict_detected: false,
          },
          limitations: [],
          processing_duration_ms: 19.2,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    const res = await queryClinicalRag({ question: "When to refer PDR?" });
    expect(res.answer_status).toBe("grounded");
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://localhost:8000/api/v1/clinical-rag/query");
    expect(init.headers).toEqual({ "Content-Type": "application/json" });
    expect(init.method).toBe("POST");
  });

  it("silently refreshes expired access session on 401 and retries once", async () => {
    let profileCalls = 0;
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/csrf")) {
        return Promise.resolve(
          new Response(JSON.stringify({ csrf_token: "csrf-fresh" }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          })
        );
      }
      if (url.endsWith("/api/v1/auth/refresh")) {
        return Promise.resolve(
          new Response(JSON.stringify({ csrf_token: "csrf-rotated" }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          })
        );
      }
      if (url.endsWith("/api/v1/patients/me/profile")) {
        profileCalls += 1;
        if (profileCalls === 1) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                detail: {
                  code: "authentication_required",
                  message: "Authentication credentials were not provided.",
                },
              }),
              { status: 401, headers: { "Content-Type": "application/json" } }
            )
          );
        }
        return Promise.resolve(
          new Response(JSON.stringify({ id: "pat-1", full_name: "Shariar" }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          })
        );
      }
      return Promise.reject(new Error(`Unexpected URL: ${url}`));
    });
    vi.stubGlobal("fetch", fetchMock);

    const res = await apiRequestJson<{ id: string }>("/api/v1/patients/me/profile", {
      method: "GET",
      credentials: "include",
    });
    expect(res.id).toBe("pat-1");
    expect(profileCalls).toBe(2);
    expect(fetchMock.mock.calls.some(([u]) => String(u).endsWith("/api/v1/auth/refresh"))).toBe(
      true
    );
  });

  it("rotates stale CSRF header after 401 refresh and recovers from 403 csrf_validation_failed", async () => {
    let postCalls = 0;
    const sentCsrfHeaders: Array<string | undefined> = [];
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/csrf")) {
        return Promise.resolve(
          new Response(JSON.stringify({ csrf_token: "csrf-live-cookie" }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          })
        );
      }
      if (url.endsWith("/api/v1/auth/refresh")) {
        return Promise.resolve(
          new Response(JSON.stringify({ csrf_token: "csrf-rotated" }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          })
        );
      }
      if (url.endsWith("/api/v1/analysis")) {
        postCalls += 1;
        const headers = (init?.headers ?? {}) as Record<string, string>;
        sentCsrfHeaders.push(headers["X-CSRF-Token"]);
        if (postCalls === 1) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                detail: {
                  code: "authentication_required",
                  message: "Expired.",
                },
              }),
              { status: 401, headers: { "Content-Type": "application/json" } }
            )
          );
        }
        if (postCalls === 2) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                detail: {
                  code: "csrf_validation_failed",
                  message: "Invalid CSRF protection token.",
                },
              }),
              { status: 403, headers: { "Content-Type": "application/json" } }
            )
          );
        }
        return Promise.resolve(
          new Response(JSON.stringify({ ok: true }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          })
        );
      }
      return Promise.reject(new Error(`Unexpected URL: ${url}`));
    });
    vi.stubGlobal("fetch", fetchMock);

    const res = await apiRequestJson<{ ok: boolean }>("/api/v1/analysis", {
      method: "POST",
      credentials: "include",
      headers: { "X-CSRF-Token": "csrf-stale" },
    });

    expect(res.ok).toBe(true);
    expect(postCalls).toBe(3);
    expect(sentCsrfHeaders).toEqual(["csrf-stale", "csrf-rotated", "csrf-live-cookie"]);
  });
});
