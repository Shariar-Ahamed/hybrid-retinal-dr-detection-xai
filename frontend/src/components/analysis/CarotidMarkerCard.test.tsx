import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { CarotidMarkerCard } from "@/components/analysis/CarotidMarkerCard";

const PHOTO = "data:image/png;base64,iVBORw0KGgo=";

function mockApi(body: unknown, status: number) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) =>
      String(input).startsWith("data:")
        ? { blob: async () => new Blob(["x"], { type: "image/png" }) }
        : new Response(JSON.stringify(body), {
            status,
            headers: { "Content-Type": "application/json" },
          })
    )
  );
}

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000");
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("CarotidMarkerCard", () => {
  it("shows the score with the age and sex comparison", async () => {
    mockApi(
      {
        score: 0.72,
        threshold: 0.5675,
        above_cutoff: true,
        overlay_data_url: PHOTO,
        test_results: {
          patients: 411,
          image_auc: 0.785,
          image_auc_low: 0.737,
          image_auc_high: 0.831,
          sensitivity: 0.809,
          specificity: 0.617,
          age_sex_auc: 0.833,
          image_age_sex_auc: 0.833,
        },
        dataset: "China-Fundus-CIMT",
        disclaimer: "Experimental research output.",
      },
      200
    );
    render(<CarotidMarkerCard imageUrl={PHOTO} fileName="eye.png" />);
    expect(await screen.findByText("Above cut-off")).toBeInTheDocument();
    expect(screen.getByText("0.72")).toBeInTheDocument();
    expect(screen.getByText(/Age and sex alone: AUC 0\.83/)).toBeInTheDocument();
  });

  it("shows an error without breaking the page when the model is missing", async () => {
    mockApi(
      { detail: { code: "model_not_ready", message: "Not available." } },
      503
    );
    render(<CarotidMarkerCard imageUrl={PHOTO} fileName="eye.png" />);
    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });
});
