"use client";

import React from "react";
import { Loader2, Send, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";

const EXPLICIT_CLINICAL_DOMAIN_RE =
  /\b(diabetic retinopathy|retinopathy|npdr|pdr|icdr|macular edema|dme|vegf|photocoagulation|4-2-1|hba1c|metformin|fundus|retinal|microaneurysm|hemorrhage|exudate)\b/i;

const VAGUE_SCAN_CONTEXT_RE =
  /\b(this|the|my|patient'?s?)\s+(condition|conditon|result|stage|grade|scan|finding|findings|report|case|disease|status)\b|\b(what next|next step|follow[- ]?up|referral|recommend|manage|explain|overview|summary)\b/i;

/**
 * Enrich vague follow-up prompts (e.g. "What is the condition explain") with the
 * patient's detected ICDR stage while leaving explicit domain and out-of-domain queries intact.
 */
export function buildScanContextRagQuery(
  rawQuestion: string,
  predictedGrade?: number | null,
  predictedLabel?: string | null
): string {
  const cleaned = rawQuestion.trim();
  if (!cleaned || predictedGrade === null || predictedGrade === undefined) {
    return cleaned;
  }
  const label = (predictedLabel || `Grade ${predictedGrade}`).trim();
  if (EXPLICIT_CLINICAL_DOMAIN_RE.test(cleaned)) {
    return cleaned;
  }
  if (VAGUE_SCAN_CONTEXT_RE.test(cleaned)) {
    return `For Diabetic Retinopathy Grade ${predictedGrade} (${label}): ${cleaned}`;
  }
  return cleaned;
}

interface QuickPromptOption {
  id: string;
  label: string;
  query: string;
}

function getQuickPrompts(
  predictedGrade?: number | null,
  predictedLabel?: string | null
): QuickPromptOption[] {
  const hasStage =
    predictedGrade !== null &&
    predictedGrade !== undefined &&
    Boolean(predictedLabel);
  const stagePhrase = hasStage
    ? `Diabetic Retinopathy Grade ${predictedGrade} (${predictedLabel})`
    : "diabetic retinopathy";

  return [
    {
      id: "explain-stage",
      label: hasStage ? `Explain Grade ${predictedGrade}` : "Explain ICDR stages",
      query: hasStage
        ? `Explain the clinical features, fundus findings, and screening significance of ${stagePhrase}.`
        : "Explain the 5-stage ICDR diabetic retinopathy severity classification.",
    },
    {
      id: "referral",
      label: "Referral & follow-up",
      query: `What is the recommended referral urgency and follow-up screening interval for ${stagePhrase}?`,
    },
    {
      id: "rule-421",
      label: "4-2-1 rule & VTDR",
      query:
        "What is the 4-2-1 rule and what clinical signs define severe NPDR and vision-threatening diabetic retinopathy?",
    },
    {
      id: "dme-vegf",
      label: "DME & anti-VEGF",
      query:
        "How is diabetic macular edema assessed and when is anti-VEGF or laser photocoagulation indicated?",
    },
  ];
}

export interface ClinicalFollowUpFormProps {
  inputId: string;
  question: string;
  onQuestionChange: (value: string) => void;
  onAskQuestion: (effectiveQuestion: string) => void | Promise<void>;
  loading: boolean;
  error: string | null;
  placeholder?: string;
  predictedGrade?: number | null;
  predictedLabel?: string | null;
}

export function ClinicalFollowUpForm({
  inputId,
  question,
  onQuestionChange,
  onAskQuestion,
  loading,
  error,
  placeholder = "e.g. What is the follow-up protocol for this stage?",
  predictedGrade,
  predictedLabel,
}: ClinicalFollowUpFormProps) {
  const quickPrompts = getQuickPrompts(predictedGrade, predictedLabel);

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const enriched = buildScanContextRagQuery(
      question,
      predictedGrade,
      predictedLabel
    );
    void onAskQuestion(enriched);
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="pt-3 border-t border-[#E2E8F0] space-y-2.5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label
          htmlFor={inputId}
          className="block text-xs font-semibold text-[#334155]"
        >
          Ask a Clinical Guideline Question
        </label>
        {predictedGrade !== null &&
          predictedGrade !== undefined &&
          predictedLabel && (
            <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#2563EB]">
              <Sparkles className="h-3 w-3" aria-hidden="true" />
              Stage context: G{predictedGrade} ({predictedLabel})
            </span>
          )}
      </div>

      <div className="flex flex-wrap gap-1.5">
        {quickPrompts.map((chip) => (
          <button
            key={chip.id}
            type="button"
            disabled={loading}
            onClick={() => {
              onQuestionChange(chip.query);
              void onAskQuestion(chip.query);
            }}
            className="inline-flex items-center rounded-full border border-[#DBEAFE] bg-[#EFF6FF] px-2.5 py-1 text-[11px] font-medium text-[#1D4ED8] hover:bg-[#DBEAFE]/70 transition-colors cursor-pointer disabled:opacity-50"
          >
            {chip.label}
          </button>
        ))}
      </div>

      <div className="flex flex-col sm:flex-row gap-2">
        <Input
          id={inputId}
          value={question}
          onChange={(e) => onQuestionChange(e.target.value)}
          placeholder={placeholder}
        />
        <Button
          type="submit"
          variant="primary"
          size="md"
          className="shrink-0"
          disabled={loading}
        >
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          ) : (
            <Send className="h-4 w-4" aria-hidden="true" />
          )}
          Ask
        </Button>
      </div>
      {error && (
        <p role="alert" className="text-xs font-semibold text-[#B91C1C]">
          {error}
        </p>
      )}
    </form>
  );
}
