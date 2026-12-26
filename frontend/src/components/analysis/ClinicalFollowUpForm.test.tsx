import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  buildScanContextRagQuery,
  ClinicalFollowUpForm,
} from "@/components/analysis/ClinicalFollowUpForm";

describe("buildScanContextRagQuery", () => {
  it("enriches vague condition questions with the predicted ICDR grade", () => {
    expect(
      buildScanContextRagQuery("What is the conditon explain.", 2, "Moderate NPDR")
    ).toBe(
      "For Diabetic Retinopathy Grade 2 (Moderate NPDR): What is the conditon explain."
    );
  });

  it("preserves explicit domain questions and out-of-domain queries untouched", () => {
    expect(
      buildScanContextRagQuery(
        "What is the 4-2-1 rule for severe NPDR?",
        3,
        "Severe NPDR"
      )
    ).toBe("What is the 4-2-1 rule for severe NPDR?");

    expect(
      buildScanContextRagQuery(
        "How to repair a broken refrigerator?",
        0,
        "No DR"
      )
    ).toBe("How to repair a broken refrigerator?");
  });
});

describe("ClinicalFollowUpForm", () => {
  it("submits enriched queries and supports quick prompt chips", async () => {
    const user = userEvent.setup();
    const onQuestionChange = vi.fn();
    const onAskQuestion = vi.fn();

    render(
      <ClinicalFollowUpForm
        inputId="test-rag"
        question="What is the conditon explain."
        onQuestionChange={onQuestionChange}
        onAskQuestion={onAskQuestion}
        loading={false}
        error={null}
        predictedGrade={0}
        predictedLabel="No DR"
      />
    );

    await user.click(screen.getByRole("button", { name: /^Ask$/i }));
    expect(onAskQuestion).toHaveBeenCalledWith(
      "For Diabetic Retinopathy Grade 0 (No DR): What is the conditon explain."
    );

    await user.click(screen.getByRole("button", { name: "Explain Grade 0" }));
    expect(onQuestionChange).toHaveBeenCalledWith(
      "Explain the clinical features, fundus findings, and screening significance of Diabetic Retinopathy Grade 0 (No DR)."
    );
    expect(onAskQuestion).toHaveBeenCalledWith(
      "Explain the clinical features, fundus findings, and screening significance of Diabetic Retinopathy Grade 0 (No DR)."
    );
  });
});
