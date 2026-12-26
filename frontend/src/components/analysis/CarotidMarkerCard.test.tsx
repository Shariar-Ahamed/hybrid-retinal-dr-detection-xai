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
  it("shows the score and clinical disclaimer without the held-out summary stats line", async () => {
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
    expect(screen.getByText("Experimental research output.")).toBeInTheDocument();
    expect(screen.queryByText(/Age and sex alone/)).not.toBeInTheDocument();
  });

  it("shows an error without breaking the page when the model is missing", async () => {
    mockApi(
      { detail: { code: "model_not_ready", message: "Not available." } },
      503
    );
    render(<CarotidMarkerCard imageUrl={PHOTO} fileName="eye.png" />);
    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });

  it("includes credentials when fetching persisted backend scan URLs", async () => {
    const fetchSpy = vi.fn(async (input: RequestInfo | URL) =>
      String(input).includes("/scans/scan-1/image")
        ? ({
            ok: true,
            status: 200,
            blob: async () => new Blob(["img"], { type: "image/png" }),
          } as Response)
        : new Response(
            JSON.stringify({
              score: 0.41,
              threshold: 0.5675,
              above_cutoff: false,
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
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          )
    );
    vi.stubGlobal("fetch", fetchSpy);

    render(
      <CarotidMarkerCard
        imageUrl="/api/v1/scans/scan-1/image"
        fileName="persisted.png"
      />
    );
    expect(await screen.findByText("Below cut-off")).toBeInTheDocument();
    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/v1/scans/scan-1/image",
      expect.objectContaining({ credentials: "include" })
    );
  });
});
