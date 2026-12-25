"use client";

import { useSyncExternalStore } from "react";
import type { AnalysisRecord, ReviewStatus } from "@/types/retinal";
import { MOCK_ANALYSES } from "@/mock-data/workspace";

const STORAGE_KEY = "predictrx_demo_analyses_v1";
const STORE_EVENT = "predictrx-demo-store-updated";

let cachedRaw: string | null = null;
let cachedList: AnalysisRecord[] = MOCK_ANALYSES;

export function loadAllDemoAnalyses(): AnalysisRecord[] {
  if (typeof window === "undefined") {
    return MOCK_ANALYSES;
  }
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    if (!raw) {
      cachedRaw = null;
      cachedList = MOCK_ANALYSES;
      return cachedList;
    }
    if (raw === cachedRaw) {
      return cachedList;
    }
    const custom = JSON.parse(raw) as AnalysisRecord[];
    const ids = new Set(custom.map((item) => item.id));
    cachedRaw = raw;
    cachedList = [...custom, ...MOCK_ANALYSES.filter((item) => !ids.has(item.id))];
    return cachedList;
  } catch {
    return MOCK_ANALYSES;
  }
}

function getServerSnapshot(): AnalysisRecord[] {
  return MOCK_ANALYSES;
}

function subscribe(callback: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  const handler = () => callback();
  window.addEventListener(STORE_EVENT, handler);
  window.addEventListener("storage", handler);
  return () => {
    window.removeEventListener(STORE_EVENT, handler);
    window.removeEventListener("storage", handler);
  };
}

export function useDemoAnalyses(): AnalysisRecord[] {
  return useSyncExternalStore(subscribe, loadAllDemoAnalyses, getServerSnapshot);
}

export function saveDemoAnalysis(record: AnalysisRecord): void {
  if (typeof window === "undefined") return;
  try {
    const current = loadAllDemoAnalyses().filter((r) => r.isUserCreatedDemo);
    const updated = [record, ...current.filter((r) => r.id !== record.id)].slice(
      0,
      15
    );
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
    cachedRaw = null;
    window.dispatchEvent(new Event(STORE_EVENT));
  } catch {
    // Ignore storage quota errors in demo mode
  }
}

export function updateDemoReviewStatus(
  id: string,
  status: ReviewStatus
): AnalysisRecord | undefined {
  const all = loadAllDemoAnalyses();
  const target = all.find((item) => item.id === id);
  if (!target) return undefined;
  const updated: AnalysisRecord = {
    ...target,
    reviewStatus: status,
    isUserCreatedDemo: true,
  };
  saveDemoAnalysis(updated);
  return updated;
}
