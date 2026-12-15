import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  loadAllDemoAnalyses,
  saveDemoAnalysis,
  updateDemoReviewStatus,
} from "@/lib/demo-store";
import { buildDemoAnalysisRecord, MOCK_ANALYSES } from "@/mock-data/workspace";

describe("demo-store & buildDemoAnalysisRecord", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
  });

  it("creates, saves, retrieves, and updates review status in sessionStorage", () => {
    const record = buildDemoAnalysisRecord({
      id: "ANL-9901",
      patientId: "PT-9901",
      patientName: "Test Patient",
      age: 60,
      gender: "Female",
      eyeSide: "Left Eye (OS)",
      modelVariant: "densenet121",
      imageUrl: "/samples/sample-moderate.svg",
      imageName: "sample-moderate.svg",
      clinicalNotes: "HbA1c 8.5%",
      suggestedGrade: 2,
    });

    expect(record.id).toBe("ANL-9901");
    expect(record.predictedGrade).toBe(2);
    expect(record.probabilities).toHaveLength(5);
    const probSum = record.probabilities.reduce((a, b) => a + b, 0);
    expect(probSum).toBeCloseTo(100, 0);

    saveDemoAnalysis(record);
    const all = loadAllDemoAnalyses();
    expect(all[0].id).toBe("ANL-9901");
    expect(all[0].reviewStatus).toBe("Pending Review");

    const updated = updateDemoReviewStatus("ANL-9901", "Confirmed");
    expect(updated?.reviewStatus).toBe("Confirmed");
    const afterUpdate = loadAllDemoAnalyses();
    expect(afterUpdate.find((item) => item.id === "ANL-9901")?.reviewStatus).toBe(
      "Confirmed"
    );
  });

  it("handles missing or invalid record IDs safely", () => {
    const res = updateDemoReviewStatus("NON-EXISTENT-ID", "Confirmed");
    expect(res).toBeUndefined();

    window.sessionStorage.setItem("predictrx_demo_analyses_v1", "{bad-json");
    const fallback = loadAllDemoAnalyses();
    expect(fallback).toEqual(MOCK_ANALYSES);
  });

  it("does not crash when sessionStorage is unavailable or throws", () => {
    const getItemSpy = vi
      .spyOn(Storage.prototype, "getItem")
      .mockImplementation(() => {
        throw new Error("SecurityError: storage disabled");
      });
    const setItemSpy = vi
      .spyOn(Storage.prototype, "setItem")
      .mockImplementation(() => {
        throw new Error("SecurityError: storage disabled");
      });

    const list = loadAllDemoAnalyses();
    expect(list).toEqual(MOCK_ANALYSES);

    const record = buildDemoAnalysisRecord({
      id: "ANL-9902",
      patientId: "PT-9902",
      patientName: "Storage Disabled",
      age: 48,
      gender: "Male",
      eyeSide: "Right Eye (OD)",
      modelVariant: "efficientnet_b0",
      imageUrl: "/samples/sample-mild.svg",
      imageName: "sample-mild.svg",
      clinicalNotes: "",
    });
    expect(() => saveDemoAnalysis(record)).not.toThrow();

    getItemSpy.mockRestore();
    setItemSpy.mockRestore();
  });
});

