"use client";

import { useSyncExternalStore } from "react";
import type { UnifiedAnalysisResponse } from "@/lib/api/types";
import type { EyeSide, ReviewStatus } from "@/types/retinal";

const STORE_EVENT = "predictrx-real-analysis-store-updated";

export interface RealSessionContext {
  patientLabel?: string;
  patientId?: string;
  eyeSide: EyeSide;
  clinicalNotes?: string;
  fileName: string;
  imagePreviewUrl: string | null;
}

export interface StoredRealAnalysis {
  id: string;
  createdAt: string;
  context: RealSessionContext;
  response: UnifiedAnalysisResponse;
  localReviewStatus: ReviewStatus;
  imagesTruncatedFromStorage?: boolean;
}

// Strict in-memory SPA handoff cache only (never persists medical images/PHI to localStorage or sessionStorage).
const memoryStore = new Map<string, StoredRealAnalysis>();
let cachedList: StoredRealAnalysis[] = [];
const EMPTY_LIST: StoredRealAnalysis[] = [];

function rebuildCachedList(): void {
  const uniqueById = new Map<string, StoredRealAnalysis>();
  for (const entry of memoryStore.values()) {
    uniqueById.set(entry.id, entry);
  }
  cachedList = Array.from(uniqueById.values()).sort((a, b) =>
    b.createdAt.localeCompare(a.createdAt)
  );
}

export function loadAllRealAnalyses(): StoredRealAnalysis[] {
  if (typeof window === "undefined") return EMPTY_LIST;
  return cachedList;
}

export function getRealAnalysisById(id: string): StoredRealAnalysis | undefined {
  return memoryStore.get(id);
}

function getServerSnapshot(): StoredRealAnalysis[] {
  return EMPTY_LIST;
}

function subscribe(callback: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  const handler = () => callback();
  window.addEventListener(STORE_EVENT, handler);
  return () => {
    window.removeEventListener(STORE_EVENT, handler);
  };
}

export function useRealAnalyses(): StoredRealAnalysis[] {
  return useSyncExternalStore(subscribe, loadAllRealAnalyses, getServerSnapshot);
}

export function saveRealAnalysis(
  response: UnifiedAnalysisResponse,
  context: RealSessionContext
): StoredRealAnalysis {
  const canonicalId = response.persisted_analysis_id || response.request_id;
  const entry: StoredRealAnalysis = {
    id: canonicalId,
    createdAt: new Date().toISOString(),
    context,
    response,
    localReviewStatus: "Pending Review",
  };
  memoryStore.set(canonicalId, entry);
  if (response.request_id && response.request_id !== canonicalId) {
    memoryStore.set(response.request_id, entry);
  }
  rebuildCachedList();
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(STORE_EVENT));
  }
  return entry;
}

export function updateRealAnalysisReviewStatus(
  id: string,
  status: ReviewStatus
): StoredRealAnalysis | undefined {
  const existing = memoryStore.get(id);
  if (!existing) return undefined;
  const updated: StoredRealAnalysis = {
    ...existing,
    localReviewStatus: status,
  };
  memoryStore.set(existing.id, updated);
  if (
    existing.response.request_id &&
    existing.response.request_id !== existing.id
  ) {
    memoryStore.set(existing.response.request_id, updated);
  }
  rebuildCachedList();
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(STORE_EVENT));
  }
  return updated;
}

/** Clear the in-memory analysis cache (e.g. on user sign-out or test reset). */
export function clearRealAnalyses(): void {
  memoryStore.clear();
  cachedList = [];
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(STORE_EVENT));
  }
}

export const clearRealAnalysesForTests = clearRealAnalyses;
