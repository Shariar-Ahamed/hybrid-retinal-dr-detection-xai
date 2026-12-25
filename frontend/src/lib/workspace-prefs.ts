"use client";

import { useMemo, useSyncExternalStore } from "react";
import type { ModelVariant } from "@/types/retinal";

export const WORKSPACE_PREFS_STORAGE_KEY = "predictrx_workspace_prefs_v1";
const PREFS_UPDATED_EVENT = "predictrx:workspace-prefs";

const VALID_BACKBONES = new Set<ModelVariant>([
  "efficientnet_b0",
  "densenet121",
  "resnet50",
]);

export interface WorkspacePreferences {
  displayName?: string;
  department: string;
  defaultBackbone: ModelVariant;
  themeMode: string;
  notifyVtdr: boolean;
  notifyLowConf: boolean;
}

export const DEFAULT_WORKSPACE_PREFERENCES: WorkspacePreferences = {
  department: "Ophthalmology Screening Desk",
  defaultBackbone: "efficientnet_b0",
  themeMode: "light",
  notifyVtdr: true,
  notifyLowConf: true,
};

export function normalizeModelVariant(value: unknown): ModelVariant {
  if (typeof value === "string" && VALID_BACKBONES.has(value as ModelVariant)) {
    return value as ModelVariant;
  }
  return DEFAULT_WORKSPACE_PREFERENCES.defaultBackbone;
}

export function parseWorkspacePreferences(
  raw: string | null | undefined
): WorkspacePreferences {
  if (!raw) return DEFAULT_WORKSPACE_PREFERENCES;
  try {
    const parsed = JSON.parse(raw) as Partial<WorkspacePreferences>;
    return {
      displayName:
        typeof parsed.displayName === "string" ? parsed.displayName : undefined,
      department:
        typeof parsed.department === "string" && parsed.department.trim()
          ? parsed.department
          : DEFAULT_WORKSPACE_PREFERENCES.department,
      defaultBackbone: normalizeModelVariant(parsed.defaultBackbone),
      themeMode:
        typeof parsed.themeMode === "string" && parsed.themeMode.trim()
          ? parsed.themeMode
          : DEFAULT_WORKSPACE_PREFERENCES.themeMode,
      notifyVtdr:
        typeof parsed.notifyVtdr === "boolean"
          ? parsed.notifyVtdr
          : DEFAULT_WORKSPACE_PREFERENCES.notifyVtdr,
      notifyLowConf:
        typeof parsed.notifyLowConf === "boolean"
          ? parsed.notifyLowConf
          : DEFAULT_WORKSPACE_PREFERENCES.notifyLowConf,
    };
  } catch {
    return DEFAULT_WORKSPACE_PREFERENCES;
  }
}

function readRawPrefsSnapshot(): string {
  if (typeof window === "undefined") return "";
  try {
    return window.localStorage.getItem(WORKSPACE_PREFS_STORAGE_KEY) || "";
  } catch {
    return "";
  }
}

function subscribePrefs(onStoreChange: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  const onStorage = (e: StorageEvent) => {
    if (!e.key || e.key === WORKSPACE_PREFS_STORAGE_KEY) {
      onStoreChange();
    }
  };
  window.addEventListener("storage", onStorage);
  window.addEventListener(PREFS_UPDATED_EVENT, onStoreChange);
  return () => {
    window.removeEventListener("storage", onStorage);
    window.removeEventListener(PREFS_UPDATED_EVENT, onStoreChange);
  };
}

/** Hydration-safe reactive hook backed by browser localStorage preferences. */
export function useWorkspacePreferences(): WorkspacePreferences {
  const raw = useSyncExternalStore(subscribePrefs, readRawPrefsSnapshot, () => "");
  return useMemo(() => parseWorkspacePreferences(raw), [raw]);
}

/** Persist workspace preferences in browser localStorage and notify subscribers. */
export function saveWorkspacePreferences(prefs: WorkspacePreferences): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(
      WORKSPACE_PREFS_STORAGE_KEY,
      JSON.stringify({
        ...prefs,
        defaultBackbone: normalizeModelVariant(prefs.defaultBackbone),
      })
    );
    window.dispatchEvent(new Event(PREFS_UPDATED_EVENT));
  } catch {
    // Ignore storage quota restrictions cleanly.
  }
}
