"use client";

import React, { useEffect, useState } from "react";
import { HeartPulse, Loader2 } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { ApiClientError, apiRequestJson } from "@/lib/api/client";
import { ANALYSIS_API_TIMEOUT_MS, API_V1_PREFIX } from "@/lib/api/config";

interface CarotidMarkerResponse {
  score: number;
  threshold: number;
  above_cutoff: boolean;
  overlay_data_url: string;
  test_results: {
    patients: number;
    image_auc: number;
    image_auc_low: number;
    image_auc_high: number;
    sensitivity: number;
    specificity: number;
    age_sex_auc: number;
    image_age_sex_auc: number;
  };
  dataset: string;
  disclaimer: string;
}

export function CarotidMarkerCard({
  imageUrl,
  fileName,
}: {
  imageUrl: string | null;
  fileName: string;
}) {
  const [result, setResult] = useState<CarotidMarkerResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!imageUrl) return;
    const controller = new AbortController();
    (async () => {
      try {
        const isInlineImage =
          imageUrl.startsWith("data:") || imageUrl.startsWith("blob:");
        const imgRes = await fetch(imageUrl, {
          signal: controller.signal,
          ...(isInlineImage ? {} : { credentials: "include" as const }),
        });
        if ("ok" in imgRes && !imgRes.ok) {
          throw new Error(
            `Unable to load retinal scan image (HTTP ${imgRes.status}).`
          );
        }
        const blob = await imgRes.blob();
        const body = new FormData();
        body.append("file", blob, fileName);
        const response = await apiRequestJson<CarotidMarkerResponse>(
          `${API_V1_PREFIX}/carotid-marker`,
          {
            method: "POST",
            body,
            timeoutMs: ANALYSIS_API_TIMEOUT_MS,
            signal: controller.signal,
          }
        );
        if (!controller.signal.aborted) setResult(response);
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(
          err instanceof ApiClientError
            ? err.message
            : "The carotid marker could not be computed for this photo."
        );
      }
    })();
    return () => controller.abort();
  }, [imageUrl, fileName]);

  if (!imageUrl) return null;
  const tests = result?.test_results;

  return (
    <Card padding="md">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 mb-4 border-b border-[#E2E8F0]">
        <div className="flex items-center gap-2">
          <HeartPulse className="h-5 w-5 text-[#2563EB]" aria-hidden="true" />
          <h2 className="text-base font-bold text-[#0F172A]">
            Cardiovascular Risk Marker (Carotid)
          </h2>
        </div>
        <Badge tone="warning">Experimental</Badge>
      </div>

      {error ? (
        <p role="alert" className="text-sm text-[#991B1B]">
          {error}
        </p>
      ) : !result || !tests ? (
        <p className="flex items-center gap-2 text-sm text-[#475569]">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          Estimating the carotid marker from this photo...
        </p>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-12 gap-6">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={result.overlay_data_url}
            alt="Areas of the retina that influenced the carotid marker"
            className="md:col-span-4 w-full rounded-xl border border-[#E2E8F0] bg-[#0B1120]"
          />
          <div className="md:col-span-8 space-y-3 text-sm text-[#334155]">
            <div className="flex flex-wrap items-center gap-2.5">
              <Badge tone={result.above_cutoff ? "orange" : "success"}>
                {result.above_cutoff ? "Above cut-off" : "Below cut-off"}
              </Badge>
              <span>
                Model score <strong>{result.score.toFixed(2)}</strong> (cut-off{" "}
                {result.threshold.toFixed(2)})
              </span>
            </div>
            <p>
              {result.above_cutoff
                ? "Pattern similar to patients with a thickened carotid artery wall. Suggest a blood pressure and lipid check with a doctor."
                : "Pattern less similar to patients with a thickened carotid artery wall. This does not rule out cardiovascular risk."}
            </p>
            <p className="text-xs text-[#475569]">
              Tested on {tests.patients} held-out patients, both eyes combined:
              photo-only AUC {tests.image_auc.toFixed(2)} (95% CI{" "}
              {tests.image_auc_low.toFixed(2)}–{tests.image_auc_high.toFixed(2)}
              ), sensitivity {Math.round(tests.sensitivity * 100)}%, specificity{" "}
              {Math.round(tests.specificity * 100)}%. Age and sex alone: AUC{" "}
              {tests.age_sex_auc.toFixed(2)}.
            </p>
            <p className="text-xs text-[#475569]">{result.disclaimer}</p>
          </div>
        </div>
      )}
    </Card>
  );
}
